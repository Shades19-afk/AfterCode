"""Local-only comparison fixture. All state is per page or per browser context."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Desk(BaseHTTPRequestHandler):
    def do_GET(self):
        mode = "fixed" if self.path.startswith("/fixed/") else "broken"
        if self.path.endswith("/destination"):
            body = (
                '<title>Destination</title><a href="./">Return</a>'
                if mode == "fixed"
                else "<title>Empty</title>"
            )
        elif self.path.endswith("/stock"):
            body = "Available"
        elif self.path in {"/fixed/", "/broken/"}:
            body = (
                Path(__file__)
                .with_name("desk.html")
                .read_text(encoding="utf8")
                .replace("FIXTURE_MODE", mode)
            )
        else:
            self.send_error(404)
            return
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 4178), Desk).serve_forever()
