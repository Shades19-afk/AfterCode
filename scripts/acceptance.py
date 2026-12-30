"""Chromium acceptance against an isolated, disposable loopback server."""

import json
import sys
import time

from playwright.sync_api import expect, sync_playwright

url = sys.argv[1]
assert url.startswith("http://127.0.0.1:")
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(
        color_scheme="dark", viewport={"width": 1440, "height": 900}, has_touch=True
    )
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.set_default_timeout(12000)

    def btn(name):
        return p.get_by_role("button", name=name, exact=True)

    def widths():
        for n in [320, 360, 390, 768, 1024, 1366, 1440, 1920]:
            p.set_viewport_size({"width": n, "height": 900})
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), n
        p.set_viewport_size({"width": 1440, "height": 900})

    def audit():
        p.get_by_role("heading", name="Audit evidence").wait_for(timeout=60000)
        expect(p.locator(".centre progress")).to_have_count(0, timeout=60000)

    def export():
        with p.expect_download() as file:
            btn("JSON").click()
        return json.loads(file.value.path().read_text())

    p.goto(url)
    btn("Audit Centre").wait_for()
    p.keyboard.press("Control+k")
    q = p.get_by_role("searchbox")
    expect(q).to_be_focused()
    p.keyboard.press("Shift+Tab")
    p.keyboard.press("Shift+Tab")
    assert p.evaluate("!document.activeElement.closest('main,nav')")
    p.keyboard.press("Escape")
    p.keyboard.press("Meta+k")
    q.fill("preferences")
    p.keyboard.press("Enter")
    btn("Light").click()
    p.reload()
    expect(btn("Light")).to_have_attribute("aria-pressed", "true")
    p.go_back()
    btn("Check my app").wait_for()
    p.go_forward()
    btn("Dark").click()
    btn("Collapse navigation").click()
    p.reload()
    btn("Expand navigation").click()
    p.set_viewport_size({"width": 320, "height": 720})
    btn("Open navigation").tap()
    btn("Projects").tap()
    start = time.monotonic()
    btn("Inspect sample").tap()
    btn("Issues only").tap()
    expect(p.locator(".log:not(.history) details")).to_have_count(4)
    print("Static sample seconds", time.monotonic() - start, flush=True)
    widths()
    btn("Run again").click()
    btn("Issues only").click()
    expect(p.locator(".log:not(.history) details")).to_have_count(4)
    p.reload()
    expect(p.get_by_role("heading", name="tiny", exact=True)).to_be_visible()
    btn("Audit Centre").click()
    btn("Use built-in sample").click()
    btn("Start audit").click()
    audit()
    expect(p.locator(".issue")).to_have_count(4)
    first = export()
    assert first["status"] == "complete"
    p.get_by_label("Search findings").fill("unfinished")
    expect(p.locator(".issue")).to_have_count(1)
    p.locator(".issue summary").click()
    widths()
    p.locator(".issue").first.evaluate("e=>e.scrollIntoView({block:'center'})")
    btn("Investigate with WATSON").click()
    expect(p.locator(".wt-selection input:checked")).to_have_count(1)
    btn("Investigate").click()
    btn("Engineer").wait_for()
    btn("Expand tasks").click()
    p.locator(".mc-panel").evaluate("e=>e.scrollIntoView()")
    widths()
    p.screenshot(path="launch/media/mission.png")
    btn("Start audit").click()
    p.get_by_label("Earlier audit").wait_for()
    audit()
    assert len(export()["comparison"]["recurring"]) == 4
    print(
        "Static, comparison, keyboard, persistence, mobile, WATSON passed", flush=True
    )
    p.get_by_label("Local folder").fill("examples/nonexistent")
    btn("Start audit").click()
    p.get_by_role("alert").filter(has_text="existing local source folder").wait_for()
    btn("Projects").click()
    btn("Audit Centre").click()
    p.get_by_role("button", name="Standard Check").click()
    p.get_by_label("Local application").fill(
        url + "/api/audits/workspace/sample/broken/"
    )
    expect(btn("Start audit")).to_be_disabled()
    p.get_by_label("I approve multiple").check()
    p.get_by_text("Engines & execution limits", exact=False).first.click()
    p.get_by_label("Time budget (s)").fill("80")
    expect(p.get_by_label("I approve multiple")).not_to_be_checked()
    p.get_by_label("I approve multiple").check()
    btn("Start audit").click()
    btn("Stop audit").click()
    audit()
    assert export()["status"] == "cancelled"
    p.locator('input[name="log"]').set_input_files(
        {
            "name": "ci.log",
            "mimeType": "text/plain",
            "buffer": b"Error TS2345\nBearer synthetic-private",
        }
    )
    p.get_by_label("I approve multiple").check()
    btn("Start audit").click()
    p.locator(".centre progress").wait_for()
    audit()
    combined = export()
    print(
        "Combined",
        [(a["module"], a["status"], len(a["findings"])) for a in combined["areas"]],
        flush=True,
    )
    assert "synthetic-private" not in json.dumps(combined)
    bolt = combined["areas"][-1]
    raw = p.request.get(url + bolt["reference"]).json()
    print("Broken sample", raw["groups"][0]["samples"][0]["notes"], flush=True)
    assert combined["status"] == "partial" and bolt["status"] == "inconclusive"
    assert "Page script exception" in raw["groups"][0]["samples"][0]["notes"]
    assert all(a["status"] == "tested" for a in combined["areas"][:-1])
    p.get_by_label("Local application").fill(
        url + "/api/audits/workspace/sample/fixed/"
    )
    p.get_by_label("I approve multiple").check()
    btn("Start audit").click()
    p.locator(".centre progress").wait_for()
    audit()
    healthy = export()
    print(
        "Corrected sample",
        [(a["module"], a["status"]) for a in healthy["areas"]],
        flush=True,
    )
    assert (
        healthy["status"] == "complete" and healthy["areas"][-1]["status"] == "tested"
    )
    assert any("median" in s for s in healthy["areas"][-1]["evidence"])
    widths()
    btn("Overview").click()
    p.locator(".metrics").wait_for()
    p.get_by_text("Latest audit").wait_for()
    p.wait_for_timeout(500)
    widths()
    p.screenshot(path="launch/media/overview.png")
    btn("Report Centre").click()
    p.get_by_label("Filter audits").fill("#")
    p.locator(".report-row").first.click()
    audit()
    assert export()["id"] == healthy["id"]
    btn("Pipelines").click()
    expect(p.locator("#paste")).to_be_enabled()
    p.locator("#paste").focus()
    p.context.grant_permissions(["clipboard-write", "clipboard-read"])
    p.evaluate(
        "text=>navigator.clipboard.writeText(text)",
        "step ok\n" * 6000
        + "src/app.ts(3,5): error TS2345: Argument of type string is not assignable to number",
    )
    p.keyboard.press("Control+v")
    expect(p.locator(".drop")).to_contain_text("pasted-output.log")
    start = time.monotonic()
    btn("Analyze log").click()
    p.get_by_text("TypeScript compilation failed", exact=True).first.wait_for()
    print("6001 lines seconds", time.monotonic() - start, flush=True)
    widths()
    p.screenshot(path="launch/media/pipeline.png")
    btn("AI Settings").click()
    p.locator("main.ai").wait_for()
    expect(p.locator("main.ai")).to_contain_text("Local")
    assert not errors, errors
    print("Passed", flush=True)
    b.close()
