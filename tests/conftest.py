import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


class _Handler(BaseHTTPRequestHandler):
    server_version = "StubBackend/1.0"

    def log_message(self, *args):
        return

    def _handle(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        self.server.requests.append({
            "method": self.command,
            "path": self.path,
            "body": raw.decode("utf-8", "replace"),
            "content_type": self.headers.get("Content-Type", ""),
        })
        if self.path.startswith("/health"):
            payload = {"status": "ok"}
        elif self.path.endswith("/image/generate"):
            payload = {"asset_id": "asset_img_1", "status": "ready"}
        elif self.path.endswith("/clip"):
            payload = {"clips": [{"asset_id": "asset_clip_1"}]}
        elif self.path.endswith("/assets/asset_demo_9"):
            payload = {"id": "asset_demo_9", "type": "video"}
        else:
            payload = {"ok": True, "path": self.path}
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = _handle
    do_POST = _handle


@pytest.fixture
def stub_backend():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        yield {"url": url, "server": server, "requests": server.requests}
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
