"""Independent, bounded BOLT fixture pairs. Run with python -m benchmarks.bolt_lab."""

import asyncio
import io
import json
import os
import tempfile
import threading
import time
from contextlib import contextmanager, suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from statistics import median

import psutil
from PIL import Image
from playwright.async_api import async_playwright

from aftercode.bolt.engine import Lab
from aftercode.bolt.models import Experiment
from aftercode.scout.models import Scenario, Step

CASES = (
    "api",
    "large",
    "scale",
    "eager",
    "bundle",
    "blocking",
    "duplicate",
    "dom",
    "shift",
    "task",
    "script",
    "motion",
    "server",
    "navigation",
    "interaction",
    "memory",
    "degradation",
    "scroll",
)


def png(w, h):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), "teal").save(buf, "PNG", compress_level=0)
    return buf.getvalue()


ASSETS = {
    "/wide": png(800, 50),
    "/large": png(560, 380),
    "/medium": png(220, 150),
    "/small": png(40, 40),
}


def html(case):
    body = """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
    <title>Local test</title><script>
    const burn=n=>{let until=performance.now()+n;while(performance.now()<until){}};
    let count=0, held=[];
    </script><div id="slot"></div><h1>Laboratory</h1><button>Advance</button>
    <div style="height:180px;background:teal"></div>"""
    variants = {
        "api": "<script>fetch('/slow')</script>",
        "large": "<img src=/large>",
        "scale": "<img width=80 src=/wide>",
        "eager": "<div style='height:2400px'></div><img src=/medium>",
        "bundle": "<script src=/bundle.js></script>",
        "blocking": "<script src=/wait.js></script>",
        "duplicate": "<script>fetch('/data').then(()=>fetch('/data'))</script>",
        "dom": "<span></span>" * 1700,
        "shift": "<script>setTimeout(()=>document.querySelector('#slot').style.height='330px',180)</script>",
        "task": "<script>burn(240)</script>",
        "script": "<script>burn(550)</script>",
        "motion": """<style>@keyframes slide{to{transform:translateX(2px)}}h1{animation:slide 1s infinite}</style>
    <script>let n=0;function tick(){if(n++<9){burn(67); requestAnimationFrame(tick)}} requestAnimationFrame(tick)</script>""",
        "navigation": "<img src=/late>",
        "interaction": "<script>document.querySelector('button').onclick=()=>burn(400)</script>",
        "memory": "<script>document.querySelector('button').onclick=()=>held.push(new Array(900000).fill(++count))</script>",
        "degradation": "<script>document.querySelector('button').onclick=()=>burn(++count*170)</script>",
        "scroll": "<script>addEventListener('scroll',()=>burn(180))</script>",
        "blocked": "<script>fetch('/write',{method:'POST'}).catch(()=>{})</script>",
        "redirected": "<img src=/redirect>",
    }
    return (
        body + variants.get(case, "") + "<div style='height:3000px'></div>"
    ).encode()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = self.path
        delay = {
            "/slow": 0.65,
            "/wait.js": 0.32,
            "/bad/server": 0.94,
            "/late": 2.7,
        }.get(path, 0)
        if delay:
            time.sleep(delay)
        mime = "text/html"
        if path in ASSETS or path == "/late":
            mime = "image/png"
            payload = ASSETS.get(path, ASSETS["/small"])
        elif path.endswith(".js"):
            mime = "application/javascript"
            payload = b";" + b" " * (380000 if path == "/bundle.js" else 5)
        elif path in {"/slow", "/data"}:
            mime = "application/json"
            payload = b"{}"
        elif path.startswith("/good/"):
            other = path.split("/")[-1]
            payload = html("") + {
                "api": b"<script>fetch('/data')</script>",
                "duplicate": b"<script>fetch('/data')</script>",
                "blocking": b"<script src=/fast.js></script>",
                "bundle": b"<script src=/fast.js></script>",
                "eager": b"<div style='height:2400px'></div><img src=/medium loading=lazy>",
                "large": b"<img src=/small>",
                "scale": b"<img src=/small width=80>",
                "navigation": b"<img src=/small>",
                "motion": b"<style>@keyframes fade{to{opacity:.5}}h1{animation:fade 1s infinite}</style>",
            }.get(other, b"")
        else:
            payload = html(path.split("/")[-1])
        self.send_response(302 if path == "/redirect" else 200)
        if path == "/redirect":
            self.send_header("Location", "http://127.0.0.1:1/blocked")
        if mime == "image/png":
            self.send_header("Cache-Control", "public, max-age=300")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


@contextmanager
def fixture():
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()


def settings(url, case):
    args = {}
    if case in {"interaction", "memory", "degradation", "scroll"}:
        action = (
            Step(action="scroll", value="550")
            if case == "scroll"
            else Step(action="click", target="Advance")
        )
        args.update(
            scenario=Scenario(url=url, name="Trial", steps=[action]),
            cycles=3 if case in {"memory", "degradation"} else 1,
            approved=True,
        )
    return Experiment(url=url, samples=3, repeat=True, **args)


async def overhead(url):
    from aftercode.bolt.measure import measure
    from aftercode.bolt.network import Traffic

    spec = Experiment(url=url)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            channel=None if Path(pw.chromium.executable_path).exists() else "chrome"
        )
        pairs = []
        for i in range(6):
            times = {}
            for instrument in [False, True] if i % 2 == 0 else [True, False]:
                start = time.monotonic()
                if instrument:
                    await measure(
                        browser, spec, "desktop", {}, False, {"steps": [], "notes": []}
                    )
                else:
                    ctx = await browser.new_context(
                        viewport={"width": 1366, "height": 768},
                        service_workers="block",
                        accept_downloads=False,
                    )
                    page = await ctx.new_page()
                    traffic = Traffic(page, spec, {}, False)
                    await ctx.route("**/*", traffic.handle)
                    await ctx.route_web_socket("**/*", traffic.socket)
                    await page.goto(url)
                    await asyncio.sleep(0.55)
                    await asyncio.sleep(0.12)
                    await ctx.close()
                times[instrument] = (time.monotonic() - start) * 1000
            pairs.append(times[True] - times[False])
        await browser.close()
        return [round(x, 1) for x in pairs]


async def run(base):
    peak = 0
    stop = threading.Event()

    def monitor():
        nonlocal peak
        root = psutil.Process()
        while not stop.wait(0.1):
            total = 0
            for proc in [root, *root.children(recursive=True)]:
                with suppress(psutil.Error):
                    total += proc.memory_info().rss
            peak = max(peak, total)

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()
    start = time.monotonic()
    rows = []
    for case in CASES:
        for variant in ("bad", "good"):
            spec = settings(f"{base}/{variant}/{case}", case)
            job = Lab(spec, {})
            await job.execute()
            if not job.report["groups"]:
                raise RuntimeError(job.report["error"])
            g = job.report["groups"][0]
            samples = g["samples"]
            detected = {i["code"]: len(i["samples"]) for i in g["warnings"]}
            row = {
                "case": case,
                "variant": variant,
                "detected": detected,
                "complete": g["complete"],
                "load_ms": [
                    s["metrics"]["load"] for s in samples if s["status"] == "Measured"
                ],
                "unsupported": sorted(
                    {k for s in samples for k in s.get("unsupported", [])}
                ),
                "notes": [n for s in samples for n in s["notes"]],
                "ms": job.report["duration_ms"],
            }
            rows.append(row)
            print(row, flush=True)
    elapsed = time.monotonic() - start
    stop.set()
    thread.join()
    tp = sum(
        r["complete"] and r["detected"].get(r["case"], 0) >= 2
        for r in rows
        if r["variant"] == "bad"
    )
    fp = sum(bool(r["detected"]) for r in rows if r["variant"] == "good")
    variation = []
    for r in rows:
        vals = r["load_ms"]
        if len(vals) == 3 and median(vals):
            variation.append(
                100 * median(abs(x - median(vals)) for x in vals) / median(vals)
            )
    result = {
        "browser": job.report["browser"],
        "pairs": len(CASES),
        "tp": tp,
        "fp": fp,
        "incomplete": sum(not r["complete"] for r in rows),
        "unsupported": sum(bool(r["unsupported"]) for r in rows),
        "seconds": round(elapsed, 2),
        "peak_mib": round(peak / 1048576, 1),
        "median_relative_load_mad_pct": round(median(variation), 2)
        if variation
        else None,
        "probe_overhead_ms": await overhead(base + "/good/server"),
    }
    print(result)
    Path("benchmarks/bolt_results.json").write_text(
        json.dumps({"summary": result, "rows": rows}, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp, fixture() as base:
        os.environ["AFTERCODE_DB"] = str(Path(temp) / "bench.db")
        asyncio.run(run(base))
