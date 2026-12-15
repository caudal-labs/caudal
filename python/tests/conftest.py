from __future__ import annotations

import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


class FakeCaudal:
    """A tiny stand-in for a Caudal server: records each request and gives canned answers."""

    def __init__(self):
        self.requests: list[dict] = []
        self.status = 200
        self.next_items: dict[str, list[dict]] = {}
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _answer(self):
                length = int(self.headers.get("Content-Length") or 0)
                url = urllib.parse.urlsplit(self.path)
                fake.requests.append({
                    "method": self.command, "path": url.path,
                    "params": dict(urllib.parse.parse_qsl(url.query)),
                    "headers": dict(self.headers),
                    "body": json.loads(self.rfile.read(length)) if length else None,
                })
                if fake.status != 200:
                    out, status = {"error": "nope"}, fake.status
                elif url.path.endswith("/next"):
                    src = dict(urllib.parse.parse_qsl(url.query)).get("src", "")
                    items = fake.next_items.get(src, [{"id": "topic:a", "score": 1.234567}])
                    out, status = {"items": items, "asOf": "t"}, 200
                elif url.path.endswith("/focus"):
                    out, status = {"items": [{"id": "topic:a", "score": 1.234567}], "asOf": "t"}, 200
                elif url.path.endswith("/pathways"):
                    out, status = {"paths": [], "topEntities": [], "asOf": "t"}, 200
                elif url.path.endswith("/modulate"):
                    out, status = {"applied": 1, "asOf": "t"}, 200
                else:
                    out, status = {"accepted": 1, "asOf": "t"}, 200
                data = json.dumps(out).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_DELETE = _answer

            def log_message(self, *args):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()


@pytest.fixture
def fake_caudal():
    fake = FakeCaudal()
    yield fake
    fake.close()
