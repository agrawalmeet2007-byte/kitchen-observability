import base64
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from kitchen.monitor import Monitor, Conflict, number, rupees, stamp, metrics
from kitchen.server import make_server
from kitchen.simulator import batch


def sample(status=201, ms=200, outlet="K01", operation="order"):
    return dict(outlet=outlet, operation=operation, status=status, ms=ms, paise=12345)


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.sqlite3"
        self.logs = []
        self.m = Monitor(self.path, self.logs.append)

    def fill(self, count=20, failed=0, slow=0, now=1000):
        for i in range(count):
            self.m.record(sample(503 if i < failed else 201, 1201 if i < slow else 1200), now)


class WindowTests(Case):
    def test_indian_grouping_and_paise(self):
        self.assertEqual(number(123456789), "12,34,56,789")
        self.assertEqual(rupees(1234567809), "₹1,23,45,678.09")
        self.assertEqual(rupees(10000000), "₹1,00,000.00")

    def test_midnight_in_india(self):
        self.assertEqual(stamp(66600), "02/01/1970 00:00:00 IST")

    def test_no_traffic_is_unknown(self):
        summary = self.m.snapshot(1000)
        self.assertEqual(len(summary["outlets"]), 12)
        self.assertIsNone(summary["totals"]["p95"])
        self.assertTrue(all(not m["enough"] for m in summary["outlets"]))

    def test_minimum_sample_floor(self):
        self.fill(19, failed=19, slow=19)
        self.assertEqual(self.m.snapshot(1000)["active"], [])

    def test_exactly_five_percent_fires(self):
        self.fill(failed=1)
        self.assertEqual([a["rule"] for a in self.m.snapshot(1000)["active"]], ["errors"])

    def test_one_slow_outlier_does_not_move_p95(self):
        self.fill(slow=1)
        s = self.m.snapshot(1000)
        self.assertEqual(s["totals"]["p95"], 1200)
        self.assertFalse(s["active"])

    def test_two_slow_outliers_fire_latency(self):
        self.fill(slow=2)
        self.assertEqual(self.m.snapshot(1000)["active"][0]["rule"], "latency")

    def test_stale_then_recovery_no_duplicate_alerts(self):
        self.fill(failed=1, slow=2)
        self.m.snapshot(1000)
        m = Monitor(self.path, self.logs.append)
        self.assertEqual(len(m.snapshot(1100)["history"]), 2)
        low = m.snapshot(1300)
        self.assertEqual(low["totals"]["count"], 0)
        self.assertEqual(sum(a["stale"] for a in low["active"]), 2)
        self.fill(now=1301)
        self.assertFalse(m.snapshot(1301)["active"])
        self.assertEqual([a["state"] for a in m.snapshot(1302)["history"]],
                         ["resolved", "resolved", "firing", "firing"])

    def test_revenue_excludes_payments_and_failed_orders(self):
        rows = [sample(), sample(503), sample(operation="payment"), sample(operation="dispatch")]
        self.assertEqual(metrics(rows)["sales"], 12345)

    def test_scenario_isolates_both_incidents(self):
        batch(self.m, 1000)
        s = self.m.snapshot(1000)
        self.assertEqual(s["totals"]["count"], 300)
        self.assertEqual([(a["outlet"], a["rule"]) for a in s["active"]],
                         [("K03", "errors"), ("K09", "latency")])
        self.assertEqual(s["outlets"][2]["error_pct"], 12)
        self.assertEqual(s["outlets"][8]["p95"], 1860)
        self.assertEqual(self.m.lookup(s["active"][0]["request_id"])["status"], 503)

    def test_parallel_retries_persist_once(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.m.record(sample(), 1000, "ord-1"), range(16)))
        self.assertEqual(sum(new for row, new in results), 1)
        self.assertEqual(len(self.logs), 1)
        self.assertEqual(self.m.snapshot(1000)["totals"]["sales"], 12345)
        with self.assertRaises(Conflict):
            self.m.record(sample(502), 1002, "ord-1")

    def test_one_day_retention(self):
        self.m.record(sample(), 1000, "retention")
        self.m.snapshot(87400)
        self.assertIsNone(self.m.lookup("retention"))

    def test_invalid_or_extra_fields_rejected(self):
        for change in [dict(outlet="K13"), dict(paise=True), dict(ms=-1), dict(status=600),
                       dict(phone="private"), dict(ms=1.5), dict(operation="signup")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.m.record(sample() | change, 1000)
        self.assertFalse(self.logs)


class HTTPTests(Case):
    def setUp(self):
        super().setUp()
        self.secret = "ephemeral-test-credential-only"
        self.server = make_server("127.0.0.1", 0, self.path, False, self.secret)
        self.server.monitor.log = self.logs.append
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        thread = threading.Thread(target=self.server.serve_forever, args=(.02,), daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def get(self, route, body=None, auth=True, rid=None):
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = "Bearer " + self.secret
        if rid:
            headers["X-Request-ID"] = rid
        req = Request(self.base + route, data=body, headers=headers)
        try:
            response = urlopen(req, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            return response.status, response.headers, response.read().decode()

    def test_health_and_access_control(self):
        self.assertEqual(self.get("/healthz", auth=False)[0], 200)
        for route in ("/", "/alerts", "/metrics", "/request?id=xyz"):
            self.assertEqual(self.get(route, auth=False)[0], 401)
        self.assertEqual(self.get("/events", b"{}", auth=False)[0], 401)
        with self.assertRaises(ValueError):
            make_server("127.0.0.1", 0, self.path, False, "")

    def test_basic_login_and_stale_readiness(self):
        basic = base64.b64encode(("ops:" + self.secret).encode()).decode()
        req = Request(self.base, headers={"Authorization": "Basic " + basic})
        with urlopen(req, timeout=5) as response:
            self.assertIn("Outlet performance", response.read().decode())
        self.server.last_ok -= 21
        self.assertEqual(self.get("/healthz")[0], 503)

    def test_request_id_generation_lookup_and_replay(self):
        payload = json.dumps(sample()).encode()
        status, heads, text = self.get("/events", payload)
        rid = heads["X-Request-ID"]
        self.assertEqual(status, 201)
        self.assertEqual(json.loads(text)["request_id"], rid)
        self.assertEqual(json.loads(self.get("/request?id=" + rid)[2]), self.logs[0])
        self.assertEqual(self.get("/events", payload, rid=rid)[0], 200)
        self.assertEqual(self.get("/events", json.dumps(sample(500)).encode(), rid=rid)[0], 409)
        self.assertNotIn(self.secret, str(self.logs))

    def test_bad_payloads_and_filters(self):
        self.assertEqual(self.get("/events", b"invalid")[0], 400)
        self.assertEqual(self.get("/events", b"x" * 4097)[0], 413)
        self.assertEqual(self.get("/?outlet=K99")[0], 400)
        self.assertEqual(self.get("/?id=%3Cscript%3E")[0], 400)
        self.assertEqual(self.get("/request?id=absent")[0], 404)

    def test_rendered_dashboard_and_incidents(self):
        batch(self.server.monitor, 1000)
        self.server.latest = self.server.monitor.snapshot(1000)
        self.assertIn("1,860 ms", self.get("/")[2])
        self.assertIn("Mumbai", self.get("/?outlet=K03")[2])
        self.assertIn("Firing", self.get("/?history=1")[2])
        self.assertEqual(len(json.loads(self.get("/alerts")[2])["active"]), 2)
        self.assertIn("₹", self.get("/")[2])
