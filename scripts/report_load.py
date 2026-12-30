"""Synthetic UI stress check. Expand one disposable report in memory only."""

import json
import sys
import time
from statistics import median

from playwright.sync_api import sync_playwright

origin = sys.argv[1]
assert origin.startswith("http://127.0.0.1:")
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.goto(origin + "/#/audit")
    page.get_by_role("button", name="Use built-in sample").click()
    page.get_by_role("button", name="Start audit").click()
    page.locator(".issue").first.wait_for()
    page.locator(".centre progress").wait_for(state="detached")
    with page.expect_download() as download:
        page.get_by_role("button", name="JSON", exact=True).click()

    report = json.loads(download.value.path().read_text())
    area = next(a for a in report["areas"] if a["findings"])
    item = area["findings"][0]
    area["findings"] = [
        dict(
            item,
            fingerprint=str(i),
            title=f"Stress fixture {i}",
            location="src/" + "very-long-folder/" * 60 + "index.ts",
        )
        for i in range(1000)
    ]
    report["areas"] = [area]
    report["links"] = []
    endpoint = origin + "/api/audits/" + report["id"]
    page.route(endpoint, lambda route: route.fulfill(json=report))
    timings = []
    for i in range(3):
        start = time.monotonic()
        page.goto(origin + "/#/audit/" + report["id"])
        page.locator(".issue").nth(999).wait_for()
        timings.append(round((time.monotonic() - start) * 1000))
        print(
            "milliseconds", timings[-1], "nodes", page.locator("*").count(), flush=True
        )
        page.set_viewport_size({"width": 320, "height": 800})
        page.get_by_label("Search findings").fill("Stress fixture 999")
        page.locator(".issue summary").click()
        page.get_by_role("button", name="Investigate with WATSON").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=320")
        page.set_viewport_size({"width": 1280, "height": 720})
        page.goto("about:blank")
    print("median", median(timings))
    browser.close()
