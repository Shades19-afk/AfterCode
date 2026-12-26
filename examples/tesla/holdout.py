"""Held-out reading list, authored after the planning rules were frozen."""

from http.server import BaseHTTPRequestHandler


class ReadingList(BaseHTTPRequestHandler):
    def do_GET(self):
        html = b"""<!doctype html><html lang=en><title>Readers</title>
<link rel=icon href=data:,><h1>Reading list</h1>
<label for=nick>Reader</label><input required id=nick>
<label><input type=checkbox id=book> Bookmark</label>
<button aria-label="More books" aria-expanded="false">+</button>
<script>document.querySelector('button').onclick=e=>{document.body.append(' Book recommendations ')}</script>
</html>"""
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(html)

    def log_message(self, *args):
        pass
