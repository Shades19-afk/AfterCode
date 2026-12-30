"""Record a real browser session against a fresh, disposable AfterCode server."""

import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

dest = Path("launch/media")
url = sys.argv[1]
record = "record" in sys.argv
with sync_playwright() as pw:
    b = pw.chromium.launch()
    size = {"width": 1440, "height": 900}
    opts = (
        {"record_video_dir": "../captures", "record_video_size": size} if record else {}
    )
    ctx = b.new_context(viewport=size, color_scheme="dark", **opts)
    page = ctx.new_page()
    page.on("pageerror", lambda e: print("page error", e))
    page.set_default_timeout(14000)

    def pause(seconds):
        page.wait_for_timeout(seconds * 1000 if record else 120)

    def button(label):
        return page.get_by_role("button", name=label, exact=True)

    def click(loc):
        loc.hover()
        pause(0.65)
        loc.click()

    def shot(name):
        page.screenshot(path=dest / (name + ".png"))

    start = time.monotonic()
    page.goto(url)
    button("Start walkthrough").wait_for()
    pause(5)
    click(button("Start walkthrough"))
    button("Start inspection").wait_for()
    expect(button("Start inspection")).to_be_disabled()
    pause(5)
    click(page.get_by_role("checkbox"))
    pause(2)
    submitted = time.monotonic()
    click(button("Start inspection"))
    page.get_by_text("Why the count stays at zero").wait_for()
    print(
        "Finding (s)",
        time.monotonic() - start,
        "after submit",
        time.monotonic() - submitted,
        flush=True,
    )
    page.wait_for_selector(".frame-shot img")
    page.evaluate("scrollTo(0,146)")
    pause(5)
    shot("failure")
    click(page.get_by_text("Step evidence").first)
    page.evaluate("scrollTo(0,385)")
    pause(6)
    click(page.get_by_text("Step evidence").first)
    page.evaluate("scrollTo(0,document.body.scrollHeight)")
    pause(7)
    expect(button("Verify correction")).to_be_disabled()
    click(page.get_by_role("checkbox"))
    pause(3)
    click(button("Verify correction"))
    page.get_by_text("Correction verified for one click").wait_for()
    page.evaluate("scrollTo(0,146)")
    pause(7)
    shot("verified")
    click(page.get_by_text("Step evidence").last)
    page.evaluate("scrollTo(0,370)")
    pause(5)
    click(page.get_by_text("Step evidence").last)
    page.evaluate("scrollTo(0,document.body.scrollHeight)")
    pause(5)
    page.reload()
    button("Finish walkthrough").wait_for()
    page.evaluate("scrollTo(0,0)")
    pause(4)
    click(button("Check my app"))
    button("Start audit").wait_for()
    pause(4)
    shot("audit")
    ctx.close()
    if record:
        print(page.video.path())
    b.close()
