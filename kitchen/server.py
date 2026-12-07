import argparse
import base64
import hmac
import json
import os
import sqlite3
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .dashboard import view
from .monitor import ID, OUTLETS, Conflict, Monitor, emit, stamp
from .simulator import batch


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *_):
        # The default access log includes query strings. Keep only allow-listed fields.
        pass

    def reply(self, code, data, rid=None):
        html = isinstance(data, str)
        raw = (data if html else json.dumps(data, ensure_ascii=False)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
        if code == 401:
            self.send_header("WWW-Authenticate", 'Basic realm="Kitchen watch"')
        if rid:
            self.send_header("X-Request-ID", rid)
        self.end_headers()
        self.wfile.write(raw)

    def authorized(self):
        if self.server.demo:
            return True
        header = self.headers.get("Authorization", "").encode("latin1")
        token = self.server.token.encode()
        return (hmac.compare_digest(header, b"Bearer " + token) or
                hmac.compare_digest(header, b"Basic " + base64.b64encode(b"ops:" + token)))

    def do_POST(self):
        if not self.authorized():
            return self.reply(401, {"error": "unauthorized"})
        if self.path != "/events":
            return self.reply(404, {"error": "unknown route"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "use application/json"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                return self.reply(413, {"error": "expected 1 to 4,096 bytes"})
            data = json.loads(self.rfile.read(size))
            item, created = self.server.monitor.record(data, time.time(), self.headers.get("X-Request-ID"))
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "invalid observation or ID"})
        except Conflict:
            return self.reply(409, {"error": "request ID already used for another observation"})
        except sqlite3.Error:
            return self.reply(503, {"error": "storage unavailable"})
        self.reply(201 if created else 200, item, item["request_id"])

    def do_GET(self):
        target = urlsplit(self.path)
        if target.path == "/healthz":
            ready = time.monotonic() - self.server.last_ok < 20
            return self.reply(200 if ready else 503, {"ready": ready, "time": stamp(time.time())})
        if not self.authorized():
            return self.reply(401, {"error": "unauthorized"})
        if target.path not in ("/", "/metrics", "/alerts", "/request"):
            return self.reply(404, {"error": "unknown route"})
        query = parse_qs(target.query)
        rid = query.get("id", [""])[0]
        outlet = query.get("outlet", [""])[0]
        if (rid and not ID.fullmatch(rid)) or (outlet and outlet not in OUTLETS):
            return self.reply(400, {"error": "invalid filter"})
        try:
            match = self.server.monitor.lookup(rid) if rid else None
        except sqlite3.Error:
            return self.reply(503, {"error": "storage unavailable"})
        if target.path == "/request":
            return self.reply(200 if match else 404, match or {"error": "request not found"})
        snap = self.server.latest
        if target.path == "/metrics":
            return self.reply(200, {k: snap[k] for k in ("time", "totals", "outlets")})
        if target.path == "/alerts":
            return self.reply(200, {k: snap[k] for k in ("time", "active", "history")})
        self.reply(200, view(snap, self.server.demo, outlet, rid, match, "history" in query))


def make_server(host, port, path, demo, token):
    if not demo and (len(token) < 24 or not token.isascii() or any(c.isspace() for c in token)):
        raise ValueError("Set KITCHEN_TOKEN to at least 24 non-space ASCII characters")
    monitor = Monitor(path)
    server = ThreadingHTTPServer((host, port), Handler)
    server.monitor, server.demo, server.token = monitor, demo, token
    try:
        if demo:
            batch(monitor, time.time())
        server.latest = monitor.snapshot(time.time())
        server.last_ok = time.monotonic()
    except Exception:
        server.server_close()
        raise
    return server


def evaluate(server, stop):
    tick = 0
    while not stop.wait(5):
        try:
            tick += 1
            if server.demo and tick % 6 == 0:
                batch(server.monitor, time.time(), count=10)
            server.latest = server.monitor.snapshot(time.time())
            server.last_ok = time.monotonic()
        except sqlite3.Error:
            emit({"event": "storage_error", "time": stamp(time.time())})


def main():
    parser = argparse.ArgumentParser(description="Kitchen watch collector and dashboard")
    parser.add_argument("--demo", action="store_true", help="Generate simulated traffic locally")
    parser.add_argument("--open", action="store_true", help="Open the dashboard in your browser")
    args = parser.parse_args()
    path = os.environ.get("KITCHEN_DB", "demo.sqlite3" if args.demo else "kitchen.sqlite3")
    host = os.environ.get("KITCHEN_HOST", "127.0.0.1")
    port = int(os.environ.get("KITCHEN_PORT", "8080"))
    try:
        server = make_server(host, port, path, args.demo, os.environ.get("KITCHEN_TOKEN", ""))
    except (ValueError, sqlite3.Error, OSError) as error:
        parser.error(str(error))
    stop = threading.Event()
    worker = threading.Thread(target=evaluate, args=(server, stop), daemon=True)
    worker.start()
    url = f"http://127.0.0.1:{server.server_port}/"
    emit(dict(event="ready", mode="demo" if args.demo else "collector", time=stamp(time.time()), url=url))
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        worker.join()
        server.server_close()


if __name__ == "__main__":
    main()
