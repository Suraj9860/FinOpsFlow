"""FinOpsFlow dev server with no-cache headers for HTML/JS/CSS.

Prevents the stale-browser-tab problem (old cached index.html / module
scripts). Run:  python serve.py   →  http://127.0.0.1:8000
"""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = 8000


class NoCacheHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()


def main():
    handler = functools.partial(NoCacheHandler, directory=str(ROOT))
    with ThreadingHTTPServer(("127.0.0.1", PORT), handler) as httpd:
        print(f"FinOpsFlow serving at http://127.0.0.1:{PORT} (no-cache)")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
