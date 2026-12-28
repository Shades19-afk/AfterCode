"""Opt-in browser demo on disposable, inert source. Never execute the proposed code."""

import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def demo(root, url):
    source = root / "quote.ts"
    original = b"export function crateTotal(count: number, rate: number) {\r\n  return count + rate;\r\n}\r\n"
    source.write_bytes(original)
    (root / "quote.test.ts").write_text(
        "import {crateTotal} from './quote';\nexpect(crateTotal(2,3)).toBe(6);\n"
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=None if Path(pw.chromium.executable_path).exists() else "chrome"
        )
        page = browser.new_page(viewport={"width": 1366, "height": 850})
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        res = page.request.post(
            url + "/api/projects",
            headers={"X-Aftercode": "local"},
            data={"path": str(root)},
        )
        assert res.ok
        page.goto(url)

        def button(text):
            return page.get_by_role("button", name=text, exact=True)

        def sizes():
            for width in (1366, 820, 390, 320, 1366):
                page.set_viewport_size({"width": width, "height": 850})
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth"
                ), width

        button("Code Intelligence").click()
        button("Index project").click()
        page.locator(".ci-source pre").first.wait_for()
        button("Repair Proposals").focus()
        page.keyboard.press("Enter")
        button("Review eligibility").click()
        expect(page.locator(".fg-plan")).to_contain_text(
            "Requires developer clarification"
        )
        for name, value in [
            ("Relative file", "quote.ts"),
            ("Symbol or selector", "crateTotal"),
            (
                "Reproduction",
                "Adding crates changes the bill by one regardless of price",
            ),
            ("Intended behavior", "Bill the unit rate for every crate in the order"),
            ("Regression check", "Check an empty order has zero cost"),
        ]:
            page.get_by_label(name).fill(value)
        button("Review eligibility").click()
        plan = page.locator(".fg-plan")
        expect(plan).to_contain_text("Eligible for proposal")
        expect(plan).to_contain_text("quote.test.ts")
        sizes()
        send = button("Generate proposal")
        expect(send).to_be_disabled()
        page.get_by_label("Share these excerpts").check()
        expect(send).to_be_disabled()
        page.get_by_label("Prepare isolated").check()
        with page.expect_response("**/forge/generate", timeout=145000) as response:
            send.click()
            page.locator(".fg progress").wait_for()
        assert response.value.ok, response.value.status
        p = response.value.json()["candidates"][0]
        print("Qwen", p["state"], p["attempts"], flush=True)
        assert (
            p["available"]
            and p["state"] == "Awaiting verification"
            and not p["handoff"]["verified"]
        )
        page.locator(".fg-add").first.wait_for()
        expect(page.locator(".fg-remove").first).to_be_visible()
        expect(page.locator(".fg article")).to_contain_text("No tests were run")
        button("developer-observation").click()
        sizes()
        with page.expect_download() as file:
            button("Export patch").click()
        patch = file.value.path().read_bytes()
        assert b"a/quote.ts" in patch and b"b/quote.ts" in patch
        print(
            "Multiplication in proposed line",
            any(b"*" in line and line.startswith(b"+") for line in patch.splitlines()),
            flush=True,
        )
        page.reload()
        button("Repair Proposals").click()
        button("Export patch").wait_for()
        source.write_bytes(original + b"\r\n")
        button("Refresh history").click()
        expect(page.locator(".fg article")).to_contain_text("Stale source")
        expect(button("Export patch")).to_have_count(0)
        source.write_bytes(original)
        page.get_by_label("Rejection reason").select_option("Too risky")
        button("Reject proposal").click()
        expect(page.locator(".fg article")).to_contain_text("Too risky")
        page.once("dialog", lambda dialog: dialog.accept())
        button("Delete isolated workspace").click()
        expect(button("Delete isolated workspace")).to_have_count(0)
        assert source.read_bytes() == original and not list(
            root.parent.glob(".aftercode-forge-*/*")
        )
        assert not errors, errors
        print(
            "Review gates, keyboard, 4 widths, red/green lines, export, reload, stale source, rejection, cleanup and original bytes passed."
        )
        browser.close()


if __name__ == "__main__":
    if sys.argv[1:] != ["--local-qwen"]:
        raise SystemExit(
            "Use --local-qwen to share this disposable fixture with local Ollama."
        )
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        root = Path(tmp) / "fixture"
        root.mkdir()
        os.environ["AFTERCODE_DB"] = str(root.parent / "test.db")
        os.environ["AFTERCODE_ARTIFACTS"] = str(root.parent / "artifacts")
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("aftercode.api:app", log_level="error"))
        worker = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        worker.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(0.1)
            demo(root, f"http://127.0.0.1:{sock.getsockname()[1]}")
        finally:
            server.should_exit = True
            worker.join(timeout=5)
