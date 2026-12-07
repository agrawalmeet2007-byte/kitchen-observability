"""Verify the HTTP deployment and print a shareable, secret-free evidence record."""
import json
import os
import time
from urllib.request import urlopen
from urllib.error import URLError

base = os.getenv("BASE_URL", "http://127.0.0.1:8080")


def fetch(path):
    with urlopen(base + path, timeout=5) as response:
        assert response.status == 200
        return response.read().decode("utf-8")


def read(path):
    return json.loads(fetch(path))


def check():
    for _ in range(40):
        try:
            if read("/healthz")["ready"]:
                break
        except (URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(.5)
    else:
        raise SystemExit("Demo did not become ready")
    stats = read("/metrics")
    alerts = read("/alerts")
    assert len(stats["outlets"]) == 12
    assert stats["totals"]["count"] >= 300
    assert [(a["outlet"], a["rule"]) for a in alerts["active"]] == [("K03", "errors"), ("K09", "latency")]
    assert "₹" in fetch("/") and "Incidents (2 active)" in fetch("/")
    print("Kitchen watch  /  deployment checks")
    print(stats["time"])
    print("HTTP 200   /healthz   evaluator ready")
    print("HTTP 200   /metrics  ", len(stats["outlets"]), "outlets,", stats["totals"]["count"], "requests")
    print("HTTP 200   /alerts    two active incidents")
    for a in alerts["active"]:
        rid = a["request_id"]
        event = read("/request?id=" + rid)
        assert event["request_id"] == rid and event["outlet"] == a["outlet"]
        assert event["status"] >= 500 if a["rule"] == "errors" else event["ms"] > 1200
        assert rid in fetch("/?id=" + rid)
        print(a["outlet"], a["rule"], rid, "HTTP", event["status"], event["latency"], event["amount"])
    print("PASS   Dashboard, metrics, alerts and request lookup agree.")


if __name__ == "__main__":
    check()
