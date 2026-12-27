"""Standalone synthetic pages with switchable paired states."""

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

CSS = """
*{box-sizing:border-box}
body{margin:16px;font:16px system-ui;background:white;color:#141414}
button,input,select,a,[role=button]{display:inline-block;min-width:50px;height:36px;margin:4px;vertical-align:top}
:focus-visible{outline:3px solid blue}
section{height:60px;position:relative}
"""


def page(group: str, broken: bool) -> str:
    def pair(bad, good=""):
        return bad if broken else good

    content = ""
    if group == "forms":
        content = f"""
        <h1>Schedule</h1><{pair("h4", "h2")} id="chapter">Arrival</{pair("h4", "h2")}>
        <button id="pin" style="{pair("outline:none")}">Pin</button>
        <button id="icon">{pair("", "Save")}</button>
        <a href="/forms" id="go">{pair("", "Visit")}</a>
        <section><input id="city" {pair("", 'aria-label="City"')}>
        <select id="area" {pair("", 'aria-label="Area"')}><option>West</option></select></section>
        <img width="40" height="35" id="logo" {pair("", 'alt="Brand"')} src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'/%3E">
        <p id="hint" style="color:{pair("#bbb", "#333")}">Changes saved locally</p>
        <span role="button" id="edit" {pair("", 'tabindex="0"')}>Edit</span>
        <span role="checkbox" tabindex="0" id="box" {pair("", 'aria-checked="true"')}>Read</span>
        <div id="news" {pair('aria-live="fast"', 'aria-live="polite"')}>News</div>
        <div role="status">No messages</div>
        """
    if group == "layout":
        content = f"""
        <h1>Booking</h1>
        <section><button id="small" style="{pair("width:18px;min-width:0;height:18px;padding:0")}">+</button>
        <button aria-expanded="true" id="menu" aria-controls="choices">Destinations</button>
        <span id="choices" {pair("hidden")}>York</span></section>
        <section><div style="overflow:hidden;width:{pair(65, 250)}px" id="parent"><button id="ticket" style="width:180px">Reserve</button></div></section>
        <section><div id="title" style="overflow:hidden;white-space:nowrap;width:{pair(50, 320)}px">Your itinerary and seat details</div></section>
        <section><button id="back">Back</button><button style="position:absolute;left:{pair(5, 130)}px;width:100px">Continue</button></section>
        <section><button id="pay">Pay</button><div style="position:absolute;inset:0;{pair("background:#ddd", "pointer-events:none")}"></div></section>
        <section><div role="listbox" aria-label="Towns" id="town" style="position:absolute;right:{pair(-45, 10)}px">Oxford</div></section>
        <button id="next" style="position:absolute;left:{pair("110vw", "24px")}">Next</button>
        """
    if group == "layers":
        content = f"""
        <button id="top" style="position:fixed;top:8px;left:12px">Account</button>
        <div style="position:fixed;top:0;left:0;width:180px;height:60px;{pair("background:grey", "pointer-events:none")}"></div>
        <div id="invite" role="dialog" aria-label="Invite" style="position:fixed;bottom:{pair(-70, 20)}px;right:12px;height:110px">Invite guests</div>
        <div style="padding-top:100px"><button id="sticky">Filters</button></div>
        <div style="position:sticky;top:0;margin-top:-44px;height:48px;{pair("background:grey", "pointer-events:none")}"></div>
        <style>@keyframes wobble{{to{{transform:translateX(8px)}}}} #badge{{animation:wobble 2s infinite}}
        {pair("", "@media(prefers-reduced-motion:reduce){#badge{animation:none}}")}</style>
        <p id="badge" style="width:120px">Latest</p>
        <section style="overflow-x:auto"><button style="width:1600px">Scrollable timeline</button></section>
        <p title="Available on request" style="width:40px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">Available on request</p>
        <div role="alert">Could not sync</div><div aria-busy="true">Retrieving entries</div>
        """
    if group == "movement":
        content = f"""
        <div id="reserve" style="height:{pair(0, 240)}px"></div>
        <div id="article" style="background:#ddd;height:220px">Edition</div>
        <button>Read more</button>
        <script>setTimeout(()=>document.getElementById('reserve').style.height='240px',240)</script>
        """
    if group == "repeat":
        content = '<button onclick="counter.textContent=Number(counter.textContent)+1">Add</button><output id="counter">0</output>'
    title = pair("", "Studio") if group == "forms" else "Studio"
    lang = "" if group == "forms" and broken else 'lang="en"'
    return f'<!doctype html><html id="page" {lang}><head><title>{title}</title><style>{CSS}</style></head><body>{content}</body></html>'


@contextmanager
def serve():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            group = self.path.split("/")[-1]
            data = page(group, self.path.startswith("/bad/")).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()
