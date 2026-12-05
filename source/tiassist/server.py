"""Local web view. Bound to the LAN by default, so a phone or tablet works."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".woff2": "font/woff2",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".json": "application/json; charset=utf-8",
}


def _resolve_static(path):
    """Map a URL path to a file inside the static directory, or None."""
    relative = path[len("/static/"):].lstrip("/")
    if not relative:
        return None
    candidate = (STATIC_DIR / relative).resolve()
    try:
        candidate.relative_to(STATIC_DIR.resolve())
    except ValueError:
        return None  # traversal attempt
    return candidate if candidate.is_file() else None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    session = None

    def log_message(self, fmt, *args):  # keep the journal readable
        pass

    def _send(self, body, content_type="application/json; charset=utf-8",
              status=200, cache=False):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        # Fonts are immutable; everything else must not be cached, or the view
        # silently goes stale after an edit.
        self.send_header("Cache-Control",
                         "public, max-age=31536000, immutable" if cache else "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            index = STATIC_DIR / "index.html"
            if not index.is_file():
                self._send("static/index.html is missing", "text/plain; charset=utf-8", 500)
                return
            self._send(index.read_bytes(), CONTENT_TYPES[".html"])
        elif path.startswith("/static/"):
            target = _resolve_static(path)
            if target is None:
                self._send(json.dumps({"error": "not found"}), status=404)
                return
            content_type = CONTENT_TYPES.get(target.suffix, "application/octet-stream")
            self._send(target.read_bytes(), content_type, cache=target.suffix == ".woff2")
        elif path == "/api/state":
            self._send(json.dumps(self.session.snapshot()))
        elif path == "/api/alerts":
            self._send(json.dumps(self.session.snapshot(include_digest=False)["alerts"]))
        elif path == "/api/proposals":
            try:
                self._send(json.dumps(self.session.proposer.store.list()))
            except Exception as e:
                self._send(json.dumps({"error": f"{type(e).__name__}: {e}"}), status=500)
        else:
            self._send(json.dumps({"error": "not found"}), status=404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        payload = {}
        if length:
            try:
                payload = json.loads(self.rfile.read(length))
            except ValueError:
                payload = {}
        if self.path == "/api/ask":
            question = (payload.get("question") or "").strip()
            if not question:
                self._send(json.dumps({"error": "empty question"}), status=400)
                return
            threading.Thread(target=self.session.ask, args=(question,), daemon=True).start()
            self._send(json.dumps({"accepted": True}))
        elif self.path == "/api/brief":
            threading.Thread(target=self.session.run_briefing, daemon=True).start()
            self._send(json.dumps({"accepted": True}))
        elif self.path.startswith("/api/proposals/"):
            # /api/proposals/<id>/approve | reject — the player's decision.
            parts = self.path.strip("/").split("/")
            if len(parts) != 4 or parts[3] not in ("approve", "reject"):
                self._send(json.dumps({"error": "not found"}), status=404)
                return
            pid, verb = parts[2], parts[3]
            try:
                proposer = self.session.proposer
                result = proposer.approve(pid) if verb == "approve" else proposer.reject(pid)
                self._send(json.dumps(result))
            except KeyError:
                self._send(json.dumps({"error": f"no proposal {pid}"}), status=404)
            except ValueError as e:
                self._send(json.dumps({"error": str(e)}), status=409)
            except Exception as e:
                self._send(json.dumps({"error": f"{type(e).__name__}: {e}"}), status=500)
        else:
            self._send(json.dumps({"error": "not found"}), status=404)


def serve(session, host, port):
    handler = type("BoundHandler", (Handler,), {"session": session})
    return ThreadingHTTPServer((host, port), handler)
