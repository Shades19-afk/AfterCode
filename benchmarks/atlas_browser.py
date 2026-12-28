"""Mission Control smoke on disposable data. Optional installed Ollama, no downloads."""

import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def check(port, model):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=None if Path(pw.chromium.executable_path).exists() else "chrome"
        )
        print("Chromium", browser.version, flush=True)
        for width in (1366, 390):
            page = browser.new_page(
                viewport={"width": width, "height": 844},
                is_mobile=width < 600,
                has_touch=width < 600,
            )
            errors = []
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
            page.set_default_timeout(10000)
            page.goto(f"http://127.0.0.1:{port}/")

            def button(name, page=page):
                return page.get_by_role("button", name=name, exact=True)

            button("Audit Centre").click()
            button("Mission Control").focus()
            page.keyboard.press("Enter")
            button("Use built-in sample").click()
            mode = page.get_by_label("Execution mode")
            mode.select_option("custom")
            page.locator(".mc-config summary").first.click()
            page.get_by_label("Review project before starting").check()
            page.locator(".mc-config summary").last.click()
            page.locator(".mc-config details").last.get_by_role(
                "checkbox", name="project", exact=True
            ).check()
            button("Start audit").click()
            button("Approve project").wait_for()
            button("Pause dispatch").click()
            button("Resume").wait_for()
            expect(page.locator(".mc-panel")).to_have_count(1)
            button("Approve project").click()
            expect(button("Approve project")).to_have_count(0)
            expect(page.locator(".mc-canvas [data-state=waiting]")).to_have_count(1)
            button("Resume").click()
            expect(page.locator(".mc-canvas [data-state=completed]")).to_have_count(2)
            expect(page.locator(".mc-canvas path")).to_have_count(1)
            page.locator(".mc-canvas button").last.click()
            page.locator(".mc-panel summary").first.click()
            expect(page.locator(".mc-ref").first).to_be_visible()
            page.get_by_role("slider").press("Home")
            expect(page.locator(".mc-canvas [data-state=completed]")).to_have_count(0)
            page.get_by_role("slider").press("End")
            expect(page.locator(".mc-canvas [data-state=completed]")).to_have_count(2)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            button("Start audit").click()
            button("Approve project").wait_for()
            page.reload()
            button("Audit Centre").click()
            button("Reject project").click()
            expect(page.locator(".mc-canvas [data-state=cancelled]")).to_have_count(1)
            expect(page.locator(".mc-canvas [data-state=skipped]")).to_have_count(1)
            print(
                width,
                "approval, pause/resume, dependency, output, replay and reload verified",
                flush=True,
            )
            if model and width == 1366:
                button("Use built-in sample").click()
                page.get_by_label("Time budget (s)").fill("120")
                mode.select_option("assisted")
                button("Check connection").click()
                page.locator(".mc-config [role=status]").filter(
                    has_text=model
                ).wait_for()
                page.get_by_label("Model", exact=True).fill(model)
                page.get_by_label("Send capability IDs").check()
                button("Start audit").click()
                button("Approve planner").wait_for(timeout=55000)
                button("Approve planner").click()
                expect(page.locator(".mc-canvas [data-state=completed]")).to_have_count(
                    3
                )
                print(page.locator(".mc-panel .ac-grid").inner_text(), flush=True)
                expect(page.get_by_label("Send capability IDs")).not_to_be_checked()
            assert not errors, errors
            page.close()
        browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp, socket.socket() as sock:
        os.environ["AFTERCODE_DB"] = str(Path(temp) / "test.db")
        os.environ["AFTERCODE_ARTIFACTS"] = str(Path(temp) / "artifacts")
        sock.bind(("127.0.0.1", 0))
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
            check(sock.getsockname()[1], sys.argv[1] if len(sys.argv) > 1 else None)
        finally:
            server.should_exit = True
            worker.join(timeout=5)
