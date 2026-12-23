"""JalRakshak Operations portal server (stdlib only).

Serves this directory and proxies /api/* and /health to the existing FastAPI
backend, preserving cookies and JalRakshak headers so the secure session
cookie stays same-origin (works behind VS Code HTTPS port forwarding).

Environment:
  PORT                    listen port (default 8081)
  HOST                    bind address (default 127.0.0.1; set 0.0.0.0 for LAN/phones)
  JALRAKSHAK_BACKEND_HOST backend host (default 127.0.0.1)
  JALRAKSHAK_BACKEND_PORT backend port (default 8000)
"""
from http.client import HTTPConnection
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8081"))
BACKEND_HOST = os.environ.get("JALRAKSHAK_BACKEND_HOST", "127.0.0.1")
BACKEND_PORT = int(os.environ.get("JALRAKSHAK_BACKEND_PORT", "8000"))
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
       "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length"}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _is_api(self):
        return self.path.startswith("/api/") or self.path == "/health" or self.path.startswith("/health?")

    def do_GET(self):
        self._proxy() if self._is_api() else super().do_GET()

    def do_POST(self):
        self._proxy() if self._is_api() else self.send_error(405)

    def do_PATCH(self):
        self._proxy() if self._is_api() else self.send_error(405)

    def do_DELETE(self):
        self._proxy() if self._is_api() else self.send_error(405)

    def do_PUT(self):
        self._proxy() if self._is_api() else self.send_error(405)

    def _proxy(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
        conn = HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=60)
        try:
            conn.request(self.command, self.path, body=body, headers=headers)
            resp = conn.getresponse()
            payload = resp.read()
            self.send_response(resp.status, resp.reason)
            for key, value in resp.getheaders():
                if key.lower() not in HOP:
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if payload:
                self.wfile.write(payload)
        except OSError as exc:
            payload = ('{"detail":"Backend unavailable on port %d: %s"}'
                       % (BACKEND_PORT, str(exc).replace('"', "'"))).encode()
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        finally:
            conn.close()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print(f"JalRakshak Operations: http://{HOST}:{PORT}/")
    print(f"Proxying /api and /health to http://{BACKEND_HOST}:{BACKEND_PORT}/")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
