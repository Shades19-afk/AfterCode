"""Cold contexts, loopback production export, synthetic data only."""

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

stage, first = sys.argv[1:3]
if stage == "paired":
    pairs = [("before", first), ("after", sys.argv[3])]
    runs = [entry for i in range(6) for entry in (pairs if i % 2 == 0 else pairs[::-1])]
elif stage in {"before", "after"}:
    runs = [(stage, first)] * 5
else:
    raise SystemExit("Use before or after with one loopback URL, or paired with two.")

out = Path("launch/media")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium")
    for n, (label, endpoint) in enumerate(runs):
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        start = time.monotonic()
        page.goto(endpoint)
        nav = page.get_by_role("button", name="Audit Centre", exact=True)
        nav.wait_for()
        page.wait_for_function(
            "performance.getEntriesByType('resource').some(e=>e.name.endsWith('/api/projects'))"
        )
        elapsed = round(1000 * (time.monotonic() - start))
        js = page.evaluate(
            "performance.getEntriesByType('resource').filter(e=>e.name.includes('.js')).reduce((n,e)=>n+e.decodedBodySize,0)"
        )
        heap = page.evaluate("performance.memory.usedJSHeapSize")
        if not n and stage != "paired":
            page.wait_for_timeout(450)
            page.screenshot(path=out / f"{stage}-desktop.png")
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=out / f"{stage}-mobile.png")
            page.set_viewport_size({"width": 1440, "height": 900})
        start = time.monotonic()
        nav.click()
        page.locator(".centre").wait_for()
        print(
            json.dumps(
                {
                    "build": label,
                    "load_ms": elapsed,
                    "js": js,
                    "heap": heap,
                    "navigate_ms": round(1000 * (time.monotonic() - start)),
                }
            ),
            flush=True,
        )
        page.context.close()
    browser.close()
