"""Synthetic local fixture. Launch with python examples/scout/server.py."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

class Demo(BaseHTTPRequestHandler):
    def do_GET(self):
        fixed=self.path.startswith("/fixed/")
        if self.path in ("/","/broken/","/fixed/"):
            page=Path(__file__).with_name("index.html").read_text(encoding="utf-8")
            self.reply(200,"text/html; charset=utf-8",page.replace("FIXED_MODE",str(fixed).lower()).encode())
        elif self.path.endswith("/badge.svg") and fixed:
            self.reply(200,"image/svg+xml",b'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><circle cx="16" cy="16" r="14" fill="mediumseagreen"/></svg>')
        elif self.path.endswith("/inventory"):
            self.reply(200 if fixed else 503,"application/json",b'{"items":[]}')
        else:
            self.reply(404,"text/plain",b"Missing")

    def reply(self,status,mime,data):
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self,*args):
        pass

if __name__=="__main__":
    print("SCOUT fixture at http://127.0.0.1:4177/broken/ and /fixed/")
    ThreadingHTTPServer(("127.0.0.1",4177),Demo).serve_forever()
