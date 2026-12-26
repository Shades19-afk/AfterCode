"""Serve only synthetic app routes. The scorer and server alone read the variant key."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
APPS = ("store", "tasks", "console")


def serve(app: str, variant: str, port: int = 0) -> ThreadingHTTPServer:
    if app not in APPS or variant not in ("a", "b"):
        raise ValueError("Unknown application variant")
    key = json.loads((ROOT / "truth.json").read_text())
    flags = [key[app][i] == variant for i in range(10)]
    html = (
        (ROOT / "apps" / (app + ".html"))
        .read_text(encoding="utf8")
        .replace("__SWITCHES__", json.dumps(flags))
    )
    routes = {"/": html, "/ping": "OK", "/favicon.ico": ""}
    if app == "store":
        routes["/next"] = "<title>Collection</title>" + (
            "" if flags[3] else "<h1>Second collection</h1>"
        )
    if app == "console":
        routes["/activity"] = (
            "<title>Timeline</title><h1>"
            + ("Today" if flags[8] else "Last week")
            + "</h1>"
        )

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in routes:
                self.send_error(404)
                return
            body = routes[self.path].encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("app", choices=APPS)
    p.add_argument("variant", choices=["a", "b"])
    p.add_argument("--port", type=int, default=4180)
    args = p.parse_args()
    with serve(args.app, args.variant, args.port) as server:
        print(f"http://127.0.0.1:{server.server_port}/")
        server.serve_forever()
