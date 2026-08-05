from __future__ import annotations

import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from .store import AndonStore


class Handler(BaseHTTPRequestHandler):
    store: AndonStore
    web_root = Path.cwd() / "web"

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/state":
            self._send(json.dumps(self.store.snapshot()).encode(), "application/json")
            return
        path = self.web_root / "index.html"
        if not path.exists():
            self.send_error(404, "run from the repository root")
            return
        self._send(path.read_bytes(), "text/html; charset=utf-8")

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        values = parse_qs(self.rfile.read(length).decode())
        try:
            if self.path == "/api/start": self.store.start()
            elif self.path == "/api/stop": self.store.stop()
            elif self.path == "/api/count": self.store.count(values.get("quality", ["good"])[0])
            elif self.path == "/api/call": self.store.call(values.get("reason", ["assistance"])[0])
            elif self.path == "/api/ack": self.store.acknowledge(int(values["id"][0]))
            elif self.path == "/api/resolve": self.store.resolve(int(values["id"][0]))
            else:
                self.send_error(404)
                return
        except (ValueError, KeyError) as error:
            self.send_error(409, str(error))
            return
        self._send(json.dumps(self.store.snapshot()).encode(), "application/json")

    def _send(self, body: bytes, content_type: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


def demo(store: AndonStore) -> None:
    base = time.time() - 300
    store.start(base)
    for index in range(42):
        store.count("reject" if index in {13, 37} else "good", base + 5 * index)
    call_id = store.call("material", base + 120)
    store.acknowledge(call_id, base + 145)
    store.resolve(call_id, base + 200)


def main() -> None:
    parser = argparse.ArgumentParser(description="run a small andon and production monitor")
    parser.add_argument("--port", type=int, default=8044)
    parser.add_argument("--database", default="andonlite.sqlite")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    store = AndonStore(args.database)
    if args.demo and not store.connection.execute("SELECT 1 FROM events LIMIT 1").fetchone():
        demo(store)
    handler = type("BoundHandler", (Handler,), {"store": store})
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"andonlite: http://127.0.0.1:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

