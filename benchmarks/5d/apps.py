"""Four new loopback-only applications. Defects are assigned separately from observations."""

import io
import json
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

NAMES = ["booking", "expenses", "inventory", "documents"]
# Five defects per variant. Neither page path nor UI names encode the mapping.
ACTIVE = [{1, 4, 6, 8, 9}, {1, 2, 5, 7, 9}, {2, 5, 6, 8, 10}, {1, 3, 5, 7, 8}]


def broken(app, side, n):
    return (n in ACTIVE[app]) == (side == 0)


def shell(title, content):
    return f"""<!doctype html><html lang="en"><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>{title}</title>
    <style>body{{margin:20px auto;max-width:820px;padding:0 16px;font:17px system-ui;color:#152235;background:white}}button,input,select{{font:inherit;border:1px solid #52627a;padding:10px;margin:5px;color:#152235;background:#f3f7ff}}td,th{{padding:8px;border-bottom:1px solid #889}}a{{color:#152b61;display:inline-block;padding:12px}}:focus-visible{{outline:3px solid #2245dc}}</style>
    <main><h1>{title}</h1>{content}</main></html>""".encode()


def booking(b):
    return shell(
        "Daylight clinic",
        f"""
    <div id=notice></div><section style="width:{"790px" if b(4) else "100%"}">
    <h2>Thursday appointments</h2><p>Reserved <output id=count>1</output> · capacity <span id=cap>pending</span></p>
    <button onclick="document.getElementById('count').textContent={3 if b(1) else 2}">Reserve chair</button>
    <table id=visits><thead><tr><th>Reference</th><th>Time</th></tr></thead><tbody><tr><td>D14</td><td id=slot>09:00</td></tr></tbody></table>
    <button onclick="shiftVisit()">Move to noon</button><output id=saved></output>
    <p><button onclick="document.getElementById('clock').textContent='Thursday {"12" if b(3) else "11"}:00'">View in UTC</button>
    <output id=clock>Local 12:00 CET</output></p>
    <button id=help {" " if b(5) else 'aria-label="Booking help"'}><span aria-hidden=true>?</span></button>
    <a id=policy href="{"#" if b(9) else "#hours"}">Clinic hours</a>
    <p id=hours>Weekdays by appointment. Times use UTC+1 on the winter schedule.</p>
    <div style="height:200px;background:#e2edfa"></div></section>
    <script>
    const slot=document.getElementById('slot');slot.textContent=localStorage.visit||'09:00';
    function shiftVisit(){{slot.textContent='12:00';{"" if b(2) else "localStorage.visit='12:00';"}document.getElementById('saved').textContent='Visit saved'}}
    fetch('capacity').then(r=>r.json()).then(v=>document.getElementById('cap').textContent=v.left);
    setTimeout(()=>document.getElementById('notice').style.height='{"310" if b(7) else "0"}px',170)
    </script>""",
    )


def expenses(b):
    return shell(
        "Field expenses",
        f"""
    <h2>Travel reimbursement</h2>
    <label>Miles <input id=distance type=number value=8></label>
    <label>Rate <input id=rate type=number value=3></label>
    <button onclick="document.getElementById('total').textContent={21 if b(1) else 24}">Calculate mileage</button>
    <output id=total>0</output>
    <p id=limit style="color:{"#ddd" if b(4) else "#132231"}">Receipt required over 30</p>
    <input id=cost {'placeholder="USD"' if b(5) else 'aria-label="Claim amount"'} type=number value=-2>
    <button onclick="document.getElementById('verdict').textContent='{"Accepted" if b(3) else "Amount must be positive"}'">Check claim</button><output id=verdict></output>
    <button onclick="reorder()">Lowest first</button>
    <table id=claims><thead><tr><th>Claim</th><th>USD</th></tr></thead>
    <tbody><tr><td>Rail</td><td>20</td></tr><tr><td>Taxi</td><td>100</td></tr><tr><td>Bus</td><td>5</td></tr></tbody></table>
    <script src="ledger.js"></script>
    <script>
    const rows=document.querySelector('tbody');
    function reorder(){{[...rows.rows].sort((a,b)=>{"a.cells[1].textContent.localeCompare(b.cells[1].textContent)" if b(2) else "a.cells[1].textContent-b.cells[1].textContent"}).forEach(r=>rows.append(r))}}
    fetch('rates'){".then(()=>fetch('rates'))" if b(6) else ""};
    </script>""",
    )


def inventory(b):
    return shell(
        "Parts room",
        f"""
    <img width=90 src="part.png" {"" if b(4) else 'alt="Rack plan"'}>
    <button id=scan style="padding:0;width:{18 if b(5) else 40}px;height:{18 if b(5) else 40}px" aria-label="Scan label">+</button>
    <h2>Bin list</h2>
    <table id=bins><thead><tr><th>Part</th><th>Zone</th></tr></thead>
    <tbody><tr><td>BX</td><td>East</td></tr><tr><td>KY</td><td>West</td></tr><tr><td>GN</td><td>East</td></tr></tbody></table>
    <button onclick="document.querySelectorAll('#bins tbody tr')[1].hidden={"false" if b(1) else "true"}">East only</button>
    <button onclick="document.querySelectorAll('#bins tbody tr')[{2 if b(2) else 0}].cells[1].textContent='North'">Move BX</button>
    <button onclick="document.getElementById('ship').disabled={"false" if b(3) else "true"}">Mark empty</button>
    <button id=ship>Dispatch</button>
    <button onclick="sync()">Load stock</button>
    <table id=stock><thead><tr><th>Item</th><th>Available</th></tr></thead><tbody></tbody></table><output id=state></output>
    <script>
    async function sync(){{const list=await (await fetch('stock')).json();const r=document.querySelector('#stock tbody').insertRow();r.insertCell().textContent=list[0].id;r.insertCell().textContent={"7" if b(8) else "list[0].amount"};document.getElementById('state').textContent='Stock loaded'}}
    {'''const until=performance.now()+320;while(performance.now()<until){}''' if b(7) else ""}
    </script>""",
    )


def documents(b):
    return shell(
        "Folio processing",
        f"""
    <link rel=stylesheet href="paper.css">
    <h2>Processing queue</h2>
    <img width=540 style="max-width:90%" src="cover.png" alt="Document cover">
    <button onclick="queueFile()">Queue brief</button>
    <table id=queue><thead><tr><th>File</th><th>Status</th></tr></thead><tbody><tr><td>F8</td><td>Ready</td></tr></tbody></table>
    <button onclick="setTimeout(()=>document.getElementById('ocr').textContent='Text ready',{1300 if b(2) else 60})">Extract text</button>
    <output id=ocr>Waiting</output>
    <button onclick="document.getElementById('preview').textContent='Preview · {"notes" if b(3) else "brief"}.pdf'">Preview brief</button>
    <p id=preview>Waiting for selection</p>
    <div role=button tabindex="{-1 if b(4) else 0}" style="padding:10px" onclick="this.textContent='Rotated'" onkeydown="if(event.key==='Enter')this.click()">Rotate page</div>
    <div id=stamp style="width:65px;height:60px;background:#f2e6f8">Seal</div>
    <style>@keyframes rotate{{to{{transform:rotate(360deg)}}}}#stamp{{animation:rotate 1s infinite linear}}
    {"" if b(5) else "@media(prefers-reduced-motion:reduce){#stamp{animation:none}}"}</style>
    <select id=format {"" if b(10) else 'aria-label="Export format"'}><option>PDF</option><option>HTML</option></select>
    <script>function queueFile(){{for(let i=0;i<{2 if b(1) else 1};i++){{const row=document.querySelector('tbody').insertRow();row.insertCell().textContent='F9';row.insertCell().textContent='Pending'}}}}</script>""",
    )


PAGES = [booking, expenses, inventory, documents]


def png(w, h):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), "#43526a").save(buf, "PNG", compress_level=0)
    return buf.getvalue()


def project(root: Path, app, side):
    def b(n):
        return broken(app, side, n)

    root.mkdir(exist_ok=True)
    scripts = {"test": "unit", "build": "bundle"}
    if app == 0 and b(8):
        del scripts["build"]
    if app == 3 and b(9):
        scripts["test"] = 'echo "no test specified"'
    (root / "package.json").write_text(
        json.dumps({"scripts": scripts}), encoding="utf8"
    )
    if not (app == 1 and b(8)):
        (root / "package-lock.json").write_text("{}", encoding="utf8")
    if app == 2 and b(9):
        (root / "yarn.lock").write_text("# yarn", encoding="utf8")
    (root / "ledger.js").write_text(
        "function tax(v){"
        + (
            "throw new Error('Not implemented')"
            if app == 1 and b(10)
            else "return v*.08"
        )
        + "}",
        encoding="utf8",
    )
    if app == 1 and b(7):
        with (root / "ledger.js").open("a", encoding="utf8") as f:
            f.write("/*" + "a" * 410000 + "*/")
    faults = [
        (8, "npm ERR! Missing script: build"),
        (9, "error TS2345: incompatible value"),
        (10, "Missing environment variable"),
        (8, "npm ERR! code ERESOLVE"),
    ]
    n, message = faults[app]
    return message if b(n) else "Build succeeded\nProcess completed with exit code 0"


def serve(root, app, side, path):
    def b(n):
        return broken(app, side, n)

    if not path:
        return "text/html", PAGES[app](b)
    if path == "capacity":
        if b(6):
            time.sleep(0.72)
        return "application/json", b"{" if b(10) else b'{"left":4}'
    if path == "rates":
        return "application/json", b"{}"
    if path == "stock":
        return "application/json", b'[{"id":"BX","amount":"9"}]'
    if path == "part.png":
        return "image/png", png(820 if b(6) else 90, 44)
    if path == "cover.png":
        return "image/png", png(540, 380 if b(6) else 55)
    if path == "paper.css":
        if b(7):
            time.sleep(0.34)
        return "text/css", b"main {padding:2px}"
    if path == "ledger.js":
        return "application/javascript", (root / "ledger.js").read_bytes()
    return "text/plain", b""


@contextmanager
def host(root, app, side):
    log = project(root, app, side)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            mime, payload = serve(root, app, side, self.path.lstrip("/"))
            self.send_response(200)
            self.send_header(
                "Content-Type",
                mime + "; charset=utf-8" if mime.startswith("text/") else mime,
            )
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            try:
                self.wfile.write(payload)
            except ConnectionError:
                pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as srv:
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{srv.server_port}/", log
        finally:
            srv.shutdown()
            thread.join()
