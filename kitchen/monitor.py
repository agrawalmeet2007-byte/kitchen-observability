"""Durable observations and windowed alert evaluation."""
import json
import math
import re
import sqlite3
import uuid
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from threading import Lock

IST = timezone(timedelta(hours=5, minutes=30))
OUTLETS = {f"K{i:02d}": name for i, name in enumerate((
    "Bengaluru", "Chennai", "Mumbai", "Pune", "Delhi", "Kolkata",
    "Ahmedabad", "Jaipur", "Hyderabad", "Kochi", "Indore", "Lucknow"
), 1)}
RULES = {"errors": "Server errors", "latency": "Slow responses"}
WINDOW = 300
MINIMUM = 20
RETENTION = 86400
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}")


def stamp(ts):
    return datetime.fromtimestamp(ts, IST).strftime("%d/%m/%Y %H:%M:%S IST")


def number(n):
    digits = str(abs(n))
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.append(head[-2:])
        head = head[:-2]
    return ("-" if n < 0 else "") + ",".join([*reversed(groups), tail])


def rupees(paise):
    return f"₹{number(paise // 100)}.{paise % 100:02d}"


def emit(record):
    print(json.dumps(record, ensure_ascii=True, separators=(",", ":")), flush=True)


class Conflict(Exception):
    """An observation with this ID already contains different values."""


def validate(data, request_id):
    if not isinstance(data, dict) or set(data) != {"outlet", "operation", "status", "ms", "paise"}:
        raise ValueError("Expected outlet, operation, status, ms and paise only")
    if not isinstance(request_id, str) or not ID.fullmatch(request_id):
        raise ValueError("Invalid request ID")
    if not isinstance(data["outlet"], str) or data["outlet"] not in OUTLETS:
        raise ValueError("Unknown outlet")
    if data["operation"] not in ("order", "payment", "dispatch"):
        raise ValueError("Unknown operation")
    for field, lower, upper in (("status", 100, 599), ("ms", 0, 3600000), ("paise", 0, 10**11)):
        if type(data[field]) is not int or not lower <= data[field] <= upper:
            raise ValueError(f"Invalid {field}")


def metrics(rows):
    n = len(rows)
    failed = sum(r["status"] >= 500 for r in rows)
    times = sorted(r["ms"] for r in rows)
    return dict(count=n, errors=failed, error_pct=100 * failed / n if n else None,
                p95=times[math.ceil(.95 * n) - 1] if n else None,
                sales=sum(r["paise"] for r in rows
                          if r["operation"] == "order" and 200 <= r["status"] < 300))


def event(row):
    return {"event": "request", "time": stamp(row["ts"]),
            **{k: row[k] for k in ("request_id", "outlet", "operation", "status", "ms", "paise")},
            "amount": rupees(row["paise"]), "latency": number(row["ms"]) + " ms"}


class Monitor:
    def __init__(self, path, log=emit):
        self.path = path
        self.log = log
        self.guard = Lock()
        with closing(self.connect()) as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS requests (
                    request_id TEXT PRIMARY KEY, ts REAL, outlet TEXT,
                    operation TEXT, status INTEGER, ms INTEGER, paise INTEGER
                );
                CREATE INDEX IF NOT EXISTS by_time ON requests(ts);
                CREATE TABLE IF NOT EXISTS alerts (
                    outlet TEXT, rule TEXT, since REAL, request_id TEXT,
                    PRIMARY KEY (outlet, rule)
                );
                CREATE TABLE IF NOT EXISTS history (ts REAL, message TEXT);
            """)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    def record(self, data, now, request_id=None):
        rid = uuid.uuid4().hex if request_id is None else request_id
        validate(data, rid)
        with closing(self.connect()) as db, db:
            inserted = db.execute("""
                INSERT INTO requests VALUES (:request_id,:ts,:outlet,:operation,:status,:ms,:paise)
                ON CONFLICT(request_id) DO NOTHING
            """, dict(data, ts=now, request_id=rid)).rowcount
            row = db.execute("SELECT * FROM requests WHERE request_id=?", (rid,)).fetchone()
            if any(row[k] != v for k, v in data.items()):
                raise Conflict
        item = event(row)
        if inserted:
            self.log(item)
        return item, bool(inserted)

    def lookup(self, rid):
        with closing(self.connect()) as db:
            row = db.execute("SELECT * FROM requests WHERE request_id=?", (rid,)).fetchone()
            return event(row) if row else None

    def snapshot(self, now):
        changes = []
        with self.guard, closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM requests WHERE ts <= ?", (now - RETENTION,))
            db.execute("DELETE FROM history WHERE ts <= ?", (now - RETENTION,))
            rows = db.execute("SELECT * FROM requests WHERE ts > ? AND ts <= ? ORDER BY ts DESC, rowid DESC",
                              (now - WINDOW, now)).fetchall()
            groups = defaultdict(list)
            for row in rows:
                groups[row["outlet"]].append(row)
            outlets = []
            active = []
            for code, name in OUTLETS.items():
                group = groups[code]
                m = metrics(group)
                enough = len(group) >= MINIMUM
                flags = []
                for rule in RULES:
                    old = db.execute("SELECT * FROM alerts WHERE outlet=? AND rule=?", (code, rule)).fetchone()
                    breach = enough and (m["error_pct"] >= 5 if rule == "errors" else m["p95"] > 1200)
                    ongoing = breach or (not enough and old is not None)
                    if ongoing:
                        flags.append(rule)
                    if not enough or breach == bool(old):
                        continue
                    if breach:
                        sample = next(r for r in group if (r["status"] >= 500 if rule == "errors" else r["ms"] > 1200))
                        rid = sample["request_id"]
                        db.execute("INSERT INTO alerts VALUES (?,?,?,?)", (code, rule, now, rid))
                    else:
                        rid = old["request_id"]
                        db.execute("DELETE FROM alerts WHERE outlet=? AND rule=?", (code, rule))
                    msg = dict(event="alert", time=stamp(now), outlet=code, rule=rule,
                               state="firing" if breach else "resolved", request_id=rid,
                               count=m["count"], error_pct=round(m["error_pct"], 2), p95_ms=m["p95"])
                    db.execute("INSERT INTO history VALUES (?,?)", (now, json.dumps(msg)))
                    changes.append(msg)
                outlets.append(dict(code=code, name=name, enough=enough, flags=flags, **m))
            for a in db.execute("SELECT * FROM alerts ORDER BY outlet, rule"):
                active.append(dict(outlet=a["outlet"], rule=a["rule"], since=stamp(a["since"]),
                                   request_id=a["request_id"], stale=len(groups[a["outlet"]]) < MINIMUM))
            history = [json.loads(r[0]) for r in db.execute("SELECT message FROM history ORDER BY rowid DESC LIMIT 30")]
        for change in changes:
            self.log(change)
        return dict(time=stamp(now), totals=metrics(rows), outlets=outlets, active=active,
                    history=history, recent={c: [event(r) for r in groups[c][:25]] for c in OUTLETS})
