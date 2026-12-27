"""Serve only the built research preview and existing local snapshot on loopback."""

import argparse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import unquote, urlsplit


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        request = unquote(urlsplit(path).path)
        root, relative = (
            (self.server.data, request[6:])
            if request.startswith("/data/")
            else (self.server.app, request.lstrip("/") or "index.html")
        )
        result = (root / relative).resolve()
        if not result.is_relative_to(root) or not result.is_file():
            return str(root / "__missing__")
        return str(result)

    def end_headers(self):
        self.send_header("Content-Security-Policy", "connect-src 'self'")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("app", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("--port", type=int, default=4174)
    a = p.parse_args()
    if not (a.app / "index.html").is_file() or not a.data.is_dir():
        p.error("Missing preview or data directory")
    with ThreadingHTTPServer(("127.0.0.1", a.port), Handler) as server:
        server.app = a.app.resolve()
        server.data = a.data.resolve()
        print("http://127.0.0.1:" + str(a.port), flush=True)
        server.serve_forever()
