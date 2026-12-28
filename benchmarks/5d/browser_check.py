"""Usability probes for the exported dashboard. Separate from the locked detection study."""

import json
import os
import socket
import sys
import tempfile
import threading
import time
from contextlib import suppress
from pathlib import Path

import psutil
import uvicorn
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def check(port, base, started):
    from time import monotonic

    timings = {}

    def elapsed(since):
        return round(1000 * (monotonic() - since))

    with sync_playwright() as pw:
        b = pw.chromium.launch(
            channel=None if Path(pw.chromium.executable_path).exists() else "chrome"
        )
        page = b.new_page(viewport={"width": 1366, "height": 860})
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        url = f"http://127.0.0.1:{port}"

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def audit():
            button("Audit Centre").focus()
            page.keyboard.press("Enter")
            page.locator(".centre").wait_for()

        def ready():
            page.get_by_role("heading", name="Audit evidence", exact=True).wait_for(
                timeout=60000
            )
            expect(page.locator(".centre progress")).to_have_count(0, timeout=60000)

        def export(name):
            with page.expect_download() as download:
                button(name).click()
            return download.value.path().read_text(encoding="utf8")

        def width(n):
            page.set_viewport_size({"width": n, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), n

        start = monotonic()
        page.goto(url)
        page.get_by_role("button", name="Audit Centre").wait_for()
        timings["navigation_ms"] = elapsed(start)
        nav = monotonic()
        audit()
        timings["open_centre_ms"] = elapsed(nav)
        button("Use built-in sample").click()
        begin = monotonic()
        button("Start audit").click()
        page.get_by_text("Findings · 4 / 4", exact=True).wait_for()
        timings["submit_to_findings_ms"] = elapsed(begin)
        timings["first_visit_to_findings_ms"] = elapsed(start)
        timings["server_start_to_findings_ms"] = elapsed(started)
        ready()
        print(timings, flush=True)
        for n in (1366, 820, 390, 320):
            width(n)
        page.get_by_label("Search findings").fill("unfinished")
        page.get_by_text("Findings · 1 / 4", exact=True).wait_for()
        page.get_by_label("Search findings").fill("")
        page.locator(".centre details summary").first.focus()
        page.keyboard.press("Enter")
        assert page.locator(".centre details").first.evaluate("d=>d.open")
        exported = json.loads(export("JSON"))
        assert exported["status"] == "complete"
        assert "Possible unfinished work" in export("Markdown")
        button("Start audit").click()
        page.get_by_label("Earlier audit").wait_for()
        ready()
        assert len(json.loads(export("JSON"))["comparison"]["recurring"]) == 4
        page.get_by_label("Local folder").fill("examples/does-not-exist")
        button("Start audit").click()
        page.get_by_role("alert").filter(
            has_text="existing local source folder"
        ).wait_for()
        page.get_by_label("Local folder").fill("")
        page.get_by_role("checkbox", name="Atlas").uncheck()
        page.get_by_role("checkbox", name="Sherlock").uncheck()
        page.get_by_role("checkbox", name="Orbit").check()
        page.locator(".centre input[type=file]").set_input_files(
            {
                "name": "ci.log",
                "mimeType": "text/plain",
                "buffer": b"Error TS2345\nBearer synthetic-private",
            }
        )
        button("Start audit").click()
        page.get_by_text("TypeScript compilation failed", exact=True).wait_for()
        assert "synthetic-private" not in export("JSON")
        page.reload()
        audit()
        page.get_by_text("TypeScript compilation failed", exact=True).wait_for()
        page.get_by_role("button", name="Standard").click()
        page.get_by_label("Local application").fill(base + "/bad/navigation")
        expect(button("Start audit")).to_be_disabled()
        page.get_by_label("I approve multiple").check()
        button("Start audit").click()
        with page.expect_response(lambda r: r.url.endswith("/cancel")) as response:
            button("Stop audit").click()
        print("Cancel endpoint", response.value.status, flush=True)
        assert response.value.ok
        page.locator(".centre h4").filter(has_text="cancelled").wait_for()
        ready()
        assert json.loads(export("JSON"))["status"] == "cancelled"
        print(
            "Cancel, input recovery, log redaction, comparisons and exports passed",
            flush=True,
        )
        flow = {
            "name": "Click review",
            "url": base + "/bad/interaction",
            "steps": [{"action": "click", "target": "Advance"}],
        }
        result = page.request.post(
            url + "/api/scout/library",
            headers={"X-Aftercode": "local"},
            data={"scenario": flow},
        )
        assert result.ok
        page.reload()
        audit()
        page.get_by_role("button", name="Comprehensive").click()
        page.get_by_label("Reviewed workflow").select_option(label="Click review")
        page.get_by_label("I reviewed these").check()
        expect(button("Start audit")).to_be_disabled()
        page.get_by_label("I approve multiple").check()
        page.get_by_label("Time budget").fill("100")
        expect(page.get_by_label("I reviewed these")).not_to_be_checked()
        page.get_by_label("I reviewed these").check()
        page.get_by_label("I approve multiple").check()
        button("Start audit").click()
        button("Stop audit").wait_for()
        page.reload()
        audit()
        button("Stop audit").wait_for()
        ready()
        report = json.loads(export("JSON"))
        assert report["status"] == "partial"
        actual = [
            (a["module"], a["profile"], a["phase"])
            for a in report["areas"]
            if a["status"] == "tested"
        ]
        assert ("SCOUT", "desktop", "workflow") in actual
        for device in ("desktop", "mobile"):
            for m in ("PIXEL", "BOLT", "SCOUT", "TESLA"):
                assert (m, device, "baseline") in actual, actual
        for n in (1366, 820, 390, 320):
            width(n)
        print("Live reload, matrix and approval reset passed", flush=True)
        button("Projects").click()
        button("Inspect sample").click()
        button("Issues only").click()
        expect(page.locator(".log").last.locator("details")).to_have_count(4)
        page.reload()
        button("Run again").click()
        button("Issues only").click()
        expect(page.locator(".log").last.locator("details")).to_have_count(4)
        with page.expect_download() as dl:
            page.get_by_role("link", name="JSON", exact=True).click()
        assert len(json.loads(dl.value.path().read_text(encoding="utf8"))) == 6
        assert not errors, errors
        b.close()
    return timings


def monitor(done, memory):
    root = psutil.Process()
    while not done.wait(0.1):
        total = 0
        for proc in [root, *root.children(recursive=True)]:
            with suppress(psutil.Error):
                total += proc.memory_info().rss
        memory.append(total)


if __name__ == "__main__":
    from benchmarks.bolt_lab import fixture

    with (
        tempfile.TemporaryDirectory() as temp,
        fixture() as base,
        socket.socket() as sock,
    ):
        os.environ["AFTERCODE_DB"] = str(Path(temp) / "audit.db")
        os.environ["AFTERCODE_ARTIFACTS"] = str(Path(temp) / "artifacts")
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        memory = []
        done = threading.Event()
        thread = threading.Thread(target=monitor, args=(done, memory), daemon=True)
        thread.start()
        started = time.monotonic()
        server = uvicorn.Server(uvicorn.Config("aftercode.api:app", log_level="error"))
        worker = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        worker.start()
        try:
            for _ in range(250):
                if server.started:
                    break
                time.sleep(0.1)
            data = check(port, base, started)
            data.update(
                peak_tree_mib=round(max(memory) / 1048576, 1),
                widths=[320, 390, 820, 1366],
            )
            print(data)
            if "--record" in sys.argv:
                out = Path(__file__).with_name("usability.json")
                with out.open("x", encoding="utf8") as f:
                    json.dump(data, f, indent=2)
                    f.write("\n")
        finally:
            done.set()
            server.should_exit = True
            worker.join(timeout=5)
