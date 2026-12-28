"""Real production browser and an isolated project. Optional one local Qwen request."""

import os
import socket
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


class StaticPage(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"<!doctype html><title>Voucher test</title><main>Voucher total 7</main>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def check(port, root, model, fixture):
    (root / "amount.ts").write_text(
        "export function voucherTotal(count:number,value:number){return count+value}"
    )
    url = f"http://127.0.0.1:{port}"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=None if Path(pw.chromium.executable_path).exists() else "chrome"
        )
        page = browser.new_page(viewport={"width": 1366, "height": 844})
        page.set_default_timeout(20000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        response = page.request.post(
            url + "/api/projects",
            headers={"X-Aftercode": "local"},
            data={"path": str(root)},
        )
        assert response.ok
        key = response.json()["id"]
        flow = {
            "name": "Voucher total",
            "url": f"http://127.0.0.1:{fixture}/",
            "steps": [
                {
                    "action": "assert_text",
                    "value": "Voucher total 12",
                    "timeout_ms": 750,
                }
            ],
        }
        stored = page.request.post(
            url + "/api/scout/library",
            headers={"X-Aftercode": "local"},
            data={"scenario": flow},
        )
        assert stored.ok, stored.status
        page.goto(url)

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def sizes():
            for n in (1366, 820, 390, 320, 1366):
                page.set_viewport_size({"width": n, "height": 844})
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth"
                ), n

        button("Code Intelligence").click()
        button("Index project").click()
        page.locator(".ci-source pre").wait_for()
        button("Audit Centre").click()
        button("Mission Control").click()
        button("AI Evaluation").focus()
        page.keyboard.press("Enter")
        panel = page.locator(".ae-panel")
        expect(panel).to_contain_text("40 controlled cases", timeout=10000)
        expect(panel.locator("tbody tr")).to_have_count(7)
        for name in ("Evidence", "Abstention", "Inference", "Retrieval", "Accuracy"):
            panel.get_by_role("button", name=name, exact=True).click()
            sizes()
        panel.get_by_role("combobox", name="Case", exact=True).select_option("30")
        panel.get_by_role("combobox", name="Method", exact=True).select_option("F")
        expect(panel).to_contain_text("Orbit")
        panel.locator("details summary").first.click()
        sizes()
        for version in ["6B", "6C", "6D"]:
            panel.get_by_role("button", name=version).click()
            expect(panel).to_contain_text(
                "40 controlled cases" if version == "6D" else "32 controlled cases"
            )
            sizes()
        button("AI Evaluation").click()
        button("Use built-in sample").click()
        page.get_by_role("combobox", name="Project", exact=True).select_option(str(key))
        for name in ("Atlas", "Sherlock"):
            page.get_by_role("checkbox", name=name).uncheck()
        page.get_by_role("checkbox", name="Orbit").uncheck()
        page.get_by_role("checkbox", name="SCOUT").check()
        page.get_by_label("Reviewed workflow").select_option(label="Voucher total")
        page.get_by_label("WATSON after audit").select_option("quick")
        page.get_by_label("Investigation strategy").select_option("deterministic")
        page.get_by_label("I reviewed these").check()
        page.get_by_label("I approve multiple").check()
        button("Start audit").click()
        watson = page.locator("#watson")
        expect(watson.locator(".ae-review")).to_contain_text(
            "deterministic", timeout=20000
        )
        watson.get_by_label("Investigation mode").select_option("deep")
        watson.get_by_label("Investigation strategy").select_option("adaptive")
        watson.get_by_label("Retrieve evidence from").check()
        watson.get_by_label("Additional symptom").fill(
            "voucherTotal returns 7 instead of 12 for count 3 and value 4"
        )
        if model:
            watson.get_by_label("Use AI for WATSON").check()
            watson.get_by_label("Model", exact=True).fill(model)
            watson.get_by_label("Send check labels").check()
            watson.get_by_label("Share the symptom").check()
        with page.expect_response(
            lambda r: r.url.endswith("/investigations"), timeout=70000
        ) as wait:
            button("Investigate").click()
        assert wait.value.ok, wait.value.status
        data = wait.value.json()
        assert data["decision"]["strategy"] == "adaptive"
        assert not data["decision"]["handoff"]["eligible"]
        assert data["source"]["matches"][0]["path"] == "amount.ts"
        assert "return count+value" not in str(data)
        print(data["decision"]["routing"], data["usage"], flush=True)
        if model:
            assert data["usage"]["calls"] == 1 and not data["usage"]["fallback"]
        watson.get_by_text("Repair withheld", exact=True).click()
        expect(watson.locator(".ae-review")).to_contain_text(
            "Automatic repair is disabled"
        )
        sizes()
        page.reload()
        button("Audit Centre").click()
        expect(watson.locator(".ae-review")).to_contain_text("adaptive")
        assert not errors, errors
        print(
            browser.version,
            data["usage"],
            data["decision"]["confidence"],
            "3 studies, 5 tabs, 4 widths, keyboard, review, withholding and reload passed",
        )
        browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        root = Path(tmp) / "sandbox"
        root.mkdir()
        os.environ["AFTERCODE_DB"] = str(Path(tmp) / "data.db")
        os.environ["AFTERCODE_ARTIFACTS"] = str(Path(tmp) / "artifacts")
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("aftercode.api:app", log_level="error"))
        worker = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        worker.start()
        fixture = ThreadingHTTPServer(("127.0.0.1", 0), StaticPage)
        threading.Thread(target=fixture.serve_forever, daemon=True).start()
        try:
            for _ in range(250):
                if server.started:
                    break
                time.sleep(0.1)
            check(
                sock.getsockname()[1],
                root,
                sys.argv[1] if len(sys.argv) > 1 else None,
                fixture.server_port,
            )
        finally:
            fixture.shutdown()
            fixture.server_close()
            server.should_exit = True
            worker.join(timeout=5)
