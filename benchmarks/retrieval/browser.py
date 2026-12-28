"""Production dashboard checks against a disposable source tree. Optional installed Ollama."""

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
    root = Path(os.environ["AFTERCODE_DB"]).parent / "disposable"
    root.mkdir()
    calc = root / "amount.ts"
    calc.write_text("export function subtotal(q:number,p:number) {\n return q+p\n}\n")
    (root / "cart.tsx").write_text(
        "import {subtotal} from './amount'\nexport function Cart(){return <div>{subtotal(2,8)}</div>}\n"
    )
    (root / ".env.ts").write_text("const ignored = 123")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=None if Path(pw.chromium.executable_path).exists() else "chrome"
        )
        page = browser.new_page(viewport={"width": 1366, "height": 844})
        url = f"http://127.0.0.1:{port}"
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(15000)

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def width(n):
            page.set_viewport_size({"width": n, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), n

        response = page.request.post(
            url + "/api/projects",
            headers={"X-Aftercode": "local"},
            data={"path": str(root)},
        )
        assert response.ok
        key = response.json()["id"]
        page.goto(url)
        button("Code Intelligence").focus()
        page.keyboard.press("Enter")
        button("Index project").click()
        page.locator(".ci-source pre").wait_for()
        expect(page.locator(".ci-numbers")).to_contain_text("2Files")
        page.get_by_role("searchbox").fill("amount.ts:2")
        button("Search code").click()
        expect(page.locator(".ci-hit").first).to_contain_text("recorded line")
        expect(page.locator(".ci-source [data-mark=true]")).to_contain_text("q+p")
        for w in [1366, 820, 390, 320]:
            width(w)
        page.locator(".ci-arc button").filter(has_text="Cart").first.click()
        expect(page.locator(".ci-source pre")).to_contain_text("Cart")
        width(1366)
        button("Audit Centre").click()
        button("Use built-in sample").click()
        page.get_by_role("combobox", name="Project", exact=True).select_option(str(key))
        for name in ("Atlas", "Sherlock"):
            page.get_by_role("checkbox", name=name).uncheck()
        page.get_by_role("checkbox", name="Orbit").check()
        page.locator(".centre input[type=file]").set_input_files(
            {
                "name": "ci.log",
                "mimeType": "text/plain",
                "buffer": b"amount.ts:2:1 - error TS2322: Type 'string' is not assignable to type 'number'.",
            }
        )
        button("Mission Control").click()
        page.get_by_label("WATSON after audit").select_option("quick")
        page.get_by_label("Retrieve evidence from").check()
        button("Start audit").click()
        panel = page.locator("#watson")
        panel.locator(".ci-hit").first.click()
        expect(panel.locator(".ci-source pre")).to_contain_text("q+p")
        for w in [1366, 390, 320]:
            width(w)
        panel.get_by_label("Investigation mode").select_option("deep")
        panel.get_by_label("Retrieve evidence from").check()
        panel.get_by_label("Additional symptom").fill(
            "subtotal(2,8) should produce 16 but shows 10"
        )
        if model:
            panel.get_by_label("Use AI for WATSON").check()
            panel.get_by_label("Model", exact=True).fill(model)
            panel.get_by_label("Send check labels").check()
            panel.get_by_label("Share the symptom").check()
        with page.expect_response(
            lambda r: r.url.endswith("/investigations"), timeout=60000
        ) as wait:
            button("Investigate").click()
        assert wait.value.ok, wait.value.status
        data = wait.value.json()
        print(browser.version, data["usage"], data["source"]["decision"], flush=True)
        assert data["source"]["matches"][0]["path"] == "amount.ts"
        assert "return q+p" not in str(data)
        if model:
            assert (
                data["usage"]["calls"] == 1
                and data["usage"]["input_tokens"]
                and not data["usage"]["fallback"]
            )
            expect(panel.get_by_label("Share the symptom")).not_to_be_checked()
        calc.write_text(calc.read_text().replace("q+p", "q*p"))
        page.reload()
        button("Audit Centre").click()
        expect(panel.locator(".ci-hit").first).to_contain_text("Stale")
        panel.locator(".ci-hit").first.click()
        expect(panel.locator(".ci-source [role=alert]")).to_contain_text("Stale")
        button("Code Intelligence").click()
        expect(page.locator(".ci-status")).to_have_text("Stale index")
        button("Update index").click()
        expect(page.locator(".ci-numbers")).to_contain_text("1Reused")
        button("Rebuild").click()
        expect(page.locator(".ci-numbers")).to_contain_text("0Reused")
        page.on("dialog", lambda dialog: dialog.accept())
        button("Delete index").click()
        expect(button("Index project")).to_be_enabled()
        assert not errors, errors
        print(
            "Keyboard indexing, search, graph, automatic and historical citations, stale edits, incremental refresh, rebuild and deletion passed at 4 widths."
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
