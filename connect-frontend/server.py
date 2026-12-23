"""JalRakshak Connect portal server.

Serves this directory on port 8082 (PORT env) and proxies /api/* plus
/health to the existing FastAPI backend on 127.0.0.1:8000, preserving
cookies and JalRakshak headers so secure session cookies work same-origin
(including behind VS Code HTTPS port forwarding). Standard library only.
"""
from http.client import HTTPConnection
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent
BACKEND_HOST = os.environ.get("JALRAKSHAK_BACKEND_HOST", "127.0.0.1")
BACKEND_PORT = int(os.environ.get("JALRAKSHAK_BACKEND_PORT", "8000"))
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8082"))
HOP_HEADERS = {"connection", "keep-alive", "proxy-authenticate",
               "proxy-authorization", "te", "trailers",
               "transfer-encoding", "upgrade", "host", "content-length"}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        self.proxy() if self.is_api() else super().do_GET()

    def do_POST(self):
        self.proxy() if self.is_api() else self.send_error(405)

    def do_PUT(self):
        self.proxy() if self.is_api() else self.send_error(405)

    def do_PATCH(self):
        self.proxy() if self.is_api() else self.send_error(405)

    def do_DELETE(self):
        self.proxy() if self.is_api() else self.send_error(405)

    def is_api(self):
        return (self.path.startswith("/api/") or self.path == "/health"
                or self.path.startswith("/health?"))

    def proxy(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items()
                   if k.lower() not in HOP_HEADERS}
        conn = HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=30)
        try:
            conn.request(self.command, self.path, body=body, headers=headers)
            response = conn.getresponse()
            payload = response.read()
            self.send_response(response.status, response.reason)
            for key, value in response.getheaders():
                if key.lower() not in HOP_HEADERS:
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if payload:
                self.wfile.write(payload)
        except OSError as exc:
            payload = ('{"detail":"Backend unavailable on port 8000: %s"}'
                       % exc).encode()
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


if __name__ == "__main__":
    print(f"JalRakshak Connect: http://{HOST}:{PORT}/")
    print(f"Proxying API to http://{BACKEND_HOST}:{BACKEND_PORT}/")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
