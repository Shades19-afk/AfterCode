"""Investigation smoke on disposable data. Optional installed Ollama, no downloads."""

import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def check(port, model):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=None if Path(pw.chromium.executable_path).exists() else "chrome"
        )
        page = browser.new_page(viewport={"width": 1366, "height": 850})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(15000)
        page.goto(f"http://127.0.0.1:{port}/")

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        button("Audit Centre").click()
        button("Mission Control").click()
        button("Use built-in sample").click()
        page.get_by_role("checkbox", name="Orbit").check()
        page.locator(".centre input[type=file]").set_input_files(
            {
                "name": "ci.log",
                "mimeType": "text/plain",
                "buffer": b"npm ci\nnpm ERR! code ERESOLVE\nnpm ERR! unable to resolve dependency tree",
            }
        )
        page.get_by_label("WATSON after audit").select_option("quick")
        button("Start audit").click()
        panel = page.locator("#watson")
        panel.locator(".wt-hero").wait_for()
        print(browser.version, panel.locator(".wt-hero").inner_text(), flush=True)
        expect(panel.locator(".wt-hero")).to_contain_text("Dependency resolution")
        expect(panel.locator(".wt-edge").first).to_be_visible()
        panel.locator(".wt-edge button").first.focus()
        page.keyboard.press("Enter")
        button("Engineer").click()
        expect(panel.locator(".wt-detail").first).to_contain_text("Original record")
        panel.locator(".wt-check input").last.check()
        button("useful").click()
        expect(button("useful")).to_have_attribute("aria-pressed", "true")
        for width in (1366, 820, 390, 320):
            page.set_viewport_size({"width": width, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width
            )
        page.reload()
        button("Audit Centre").click()
        expect(button("useful")).to_have_attribute("aria-pressed", "true")
        panel.locator("summary").first.click()
        panel.locator(".wt-selection label").filter(has_text="Orbit").first.locator(
            "input"
        ).check()
        page.get_by_label("Investigation mode").select_option("deep")
        if model:
            page.get_by_label("Use AI for WATSON").check()
            button("Check connection").click()
            panel.locator("[role=status]").filter(has_text=model).wait_for()
            page.get_by_label("Model", exact=True).fill(model)
            page.get_by_label("Send check labels").check()
        with page.expect_response(
            lambda r: r.url.endswith("/investigations"), timeout=60000
        ) as wait:
            button("Investigate").click()
        response = wait.value
        assert response.ok, response.status
        result = response.json()
        print(result["usage"], [h["origin"] for h in result["hypotheses"]], flush=True)
        assert len(result["findings"]) == 1
        if model:
            assert result["usage"]["calls"] >= 1 and result["usage"]["input_tokens"]
            expect(page.get_by_label("Send check labels")).not_to_be_checked()
        expect(panel.locator(".wt-diagnosis")).to_contain_text("1 selected")
        page.get_by_label("Compare investigations").select_option(index=1)
        expect(panel.locator(".wt-detail")).to_have_count(3)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.get_by_label("Investigation history").select_option(index=1)
        expect(button("useful")).to_have_attribute("aria-pressed", "true")
        assert not errors, errors
        print(
            "Automatic, manual, keyboard, comparison, feedback, reload and 4 widths passed"
        )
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
