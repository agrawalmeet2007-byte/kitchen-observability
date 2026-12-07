from html import escape
from pathlib import Path
from urllib.parse import quote

from .monitor import OUTLETS, RULES, number, rupees

STYLE = Path(__file__).with_name("dashboard.css").read_text(encoding="utf-8")
GUIDES = {
    "errors": ("5xx rate ≥ 5%", "Group failed requests by operation. Check dependency health and recent releases. "
               "If errors began with a release, revert it and check a fresh five-minute window."),
    "latency": ("p95 > 1,200 ms", "Compare slow requests with neighbouring outlets. Check the dispatch queue "
                "and upstream timings. Pause non-essential jobs or revert a recent change.")
}


def percent(m):
    return "—" if m["error_pct"] is None else f'{m["error_pct"]:.2f}%'


def latency(m):
    return "—" if m["p95"] is None else number(m["p95"]) + " ms"


def trace_link(rid):
    return f'<a class="mono" href="/?id={quote(rid)}">{escape(rid)}</a>'


def table(heads, body):
    head = "".join(f"<th>{h}</th>" for h in heads)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def events(rows):
    body = ""
    for e in rows:
        css = "bad" if e["status"] >= 500 or e["ms"] > 1200 else ""
        body += (f'<tr><td>{e["time"]}</td><td>{trace_link(e["request_id"])}</td>'
                 f'<td>{e["operation"]}</td><td class="{css}">{e["status"]}</td>'
                 f'<td class="{css}">{e["latency"]}</td><td>{e["amount"]}</td></tr>')
    return table(["Time", "Request ID", "Operation", "Status", "Duration", "Order value"], body) if rows else "<p>No active samples.</p>"


def view(snapshot, demo=False, outlet="", rid="", match=None, history=False):
    totals = snapshot["totals"]
    label = "Simulated traffic" if demo else "Live collector"
    title = "Outlet performance"
    content = ""
    if rid:
        title = "Request lookup"
        if match:
            code = match["outlet"]
            content = f'<p><a href="/?outlet={code}">{code} · {OUTLETS[code]}</a></p>' + events([match])
            import json
            content += '<h2>JSON event</h2><pre>' + escape(json.dumps(match, indent=2, ensure_ascii=False)) + "</pre>"
        else:
            content = "<p>Request ID not found in the retained observations. Check the last 24 hours of logs.</p>"
    elif history:
        title = "Incident history"
        body = "".join(f'<tr><td>{a["time"]}</td><td>{a["outlet"]}</td><td>{RULES[a["rule"]]}</td>'
                       f'<td>{a["state"].title()}</td><td>{trace_link(a["request_id"])}</td></tr>'
                       for a in snapshot["history"])
        content = table(["Time", "Outlet", "Rule", "Transition", "Trigger request"], body) if body else "<p>No alert transitions in the last 24 hours.</p>"
    elif outlet:
        title = outlet + " · " + OUTLETS[outlet]
        totals = next(m for m in snapshot["outlets"] if m["code"] == outlet)
        content = "<h2>Latest requests</h2>" + events(snapshot["recent"][outlet])
    else:
        body = ""
        for m in sorted(snapshot["outlets"], key=lambda r: not r["flags"]):
            code = m["code"]
            state = " / ".join(RULES[f] for f in m["flags"])
            if not m["enough"]:
                state = (state + " · " if state else "") + "Low data"
            style = "bad" if m["flags"] else ("neutral" if not m["enough"] else "ok")
            width = min(100, (m["p95"] or 0) / 25)
            body += (f'<tr><td><a href="/?outlet={code}"><small>{code}</small> {m["name"]}</a></td>'
                     f'<td>{number(m["count"])}</td><td>{percent(m)}</td>'
                     f'<td><meter min="0" max="100" value="{width}"></meter>{latency(m)}</td>'
                     f'<td>{rupees(m["sales"])}</td><td class="{style}">{state or "Healthy"}</td></tr>')
        content = table(["Outlet", "Requests", "5xx rate", "p95 latency", "Order sales", "Status"], body)
        content += "<p>p95 is the time within which 95% of requests finished. Both rules need 20 requests per outlet.</p>"
    top = ""
    if not rid and not history:
        values = [("Requests", number(totals["count"])), ("Server errors", percent(totals)),
                  ("p95 latency", latency(totals)), ("Successful order sales", rupees(totals["sales"]))]
        top = '<section class="stats">' + "".join(f"<div>{k}<strong>{v}</strong></div>" for k, v in values) + "</section>"
        for a in snapshot["active"]:
            if outlet and a["outlet"] != outlet:
                continue
            code, rule = a["outlet"], a["rule"]
            threshold, guide = GUIDES[rule]
            stale = " · Low data, awaiting recovery" if a["stale"] else ""
            top += (f'<details><summary><b>{RULES[rule]}</b> &nbsp; {code} · {OUTLETS[code]} &nbsp; '
                    f'{threshold}{stale}</summary><p>Since {a["since"]} · {trace_link(a["request_id"])}</p>'
                    f'<p>{guide} <a href="/?outlet={code}">Inspect outlet</a></p></details>')
    refresh = "" if rid or history else '<meta http-equiv="refresh" content="30">'
    return f"""<!doctype html><html lang="en-IN"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">{refresh}
    <title>{title} | Kitchen watch</title><style>{STYLE}</style></head><body>
    <header><nav><a class="brand" href="/">Kitchen watch</a><a href="/">Overview</a>
    <a href="/?history=1">Incidents ({len(snapshot["active"])} active)</a>
    <form action="/" method="get"><input aria-label="Request ID" name="id" placeholder="Find a request ID" required maxlength="64"><button>Search</button></form></nav></header>
    <main><div class="stamp">{label} &nbsp; / &nbsp; {snapshot["time"]}</div>
    <h1>{title}</h1>{'<p>Rolling 5 minutes · Refreshes every 30 seconds</p>' if not rid and not history else ''}
    {top}{content}</main></body></html>"""
