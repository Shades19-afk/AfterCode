"""Real Chromium and Ollama discovery. External replies stay in process."""

import asyncio
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def exercise(url):
    from test_models import fixture, reply

    from aftercode.atlas.contracts import InvestigationRequest
    from aftercode.audit import store
    from aftercode.models.provider import Transport
    from aftercode.watson.engine import investigate

    report = fixture()
    report["investigations"] = [
        asyncio.run(investigate(report, InvestigationRequest())).model_dump()
    ]
    original = Transport.fetch
    calls = []

    async def respond(client, path, body=None):
        if client.local:
            assert path in ("/tags", "/show")
            return await original(client, path, body)
        assert path == "/chat/completions"
        calls.append(client.kind)
        return reply().json()

    with patch.object(Transport, "fetch", respond), sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=None if Path(pw.chromium.executable_path).exists() else "chrome"
        )
        page = browser.new_page()
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def widths():
            for n in (1366, 820, 390, 320):
                page.set_viewport_size({"width": n, "height": 780})
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                ), n

        page.goto(url)
        button("AI Settings").focus()
        page.keyboard.press("Enter")
        button("Test & discover").click()
        page.get_by_label("Discovered models").select_option("qwen3.5:4b")
        page.get_by_label("Compute").select_option("cpu")
        button("Save profile").click()
        expect(page.get_by_text("Settings saved.", exact=True)).to_be_visible()
        widths()
        button("Routing & limits").click()
        page.get_by_label("Default provider and model").select_option(
            "ollama/qwen3.5:4b"
        )
        page.get_by_label("Requests", exact=True).fill("3")
        widths()
        button("Save routing & limits").click()
        expect(page.get_by_text("Settings saved.", exact=True)).to_be_visible()
        page.set_viewport_size({"width": 1366, "height": 800})
        page.reload(wait_until="networkidle")
        button("AI Settings").click()
        expect(
            page.get_by_text("Default · Ollama / qwen3.5:4b", exact=False)
        ).to_be_visible()
        button("Audit Centre").click()
        button("Mission Control").focus()
        page.keyboard.press("Enter")
        button("Use built-in sample").click()
        page.get_by_label("Execution mode").select_option("assisted")
        button("Use AI Settings").first.click()
        expect(
            page.locator(".mc-config").get_by_text("ollama · qwen3.5:4b", exact=True)
        ).to_be_visible()
        expect(page.get_by_label("Send capability IDs")).not_to_be_checked()
        button("AI Settings").click()
        store.save(report)
        key = uuid4().hex
        for name in ["OpenAI", "Google Gemini"]:
            page.get_by_role("button", name=name + " Disconnected", exact=True).click()
            page.get_by_label("Credential storage").select_option("session")
            field = page.get_by_label("API key")
            expect(field).to_have_attribute("type", "password")
            field.fill(key)
            button("Save connection").click()
            expect(button("Replace connection")).to_be_visible()
            expect(button("Test & discover")).to_be_disabled()
            expect(field).to_have_value("")
            assert key not in page.content() + page.evaluate(
                "JSON.stringify([localStorage,sessionStorage])"
            )
            page.get_by_label("Model ID").fill("demo")
            with page.expect_response("**/models/settings") as response:
                button("Save profile").click()
            assert response.value.ok
            expect(button("demo")).to_be_visible()
        button("Routing & limits").click()
        page.get_by_label("Local-only mode").uncheck()
        button("Save routing & limits").click()
        expect(page.get_by_text("Settings saved.", exact=True)).to_be_visible()
        with page.expect_response("**/models/investigations") as evidence:
            button("Compare").click()
        assert evidence.value.ok and len(evidence.value.json()) == 1
        page.get_by_role("combobox", name="Investigation").select_option(index=1)
        for label in (
            "OpenAI · demo",
            "Google Gemini · demo",
            "I am authorised",
            "Approve external transmission",
        ):
            page.get_by_label(label).check()
        expect(button("Compare models")).to_be_disabled()
        assert not calls
        page.get_by_label("Approve multiple").check()
        button("Compare models").click()
        expect(page.get_by_text("Valid · Schema valid", exact=True)).to_have_count(
            2, timeout=15000
        )
        assert sorted(calls) == ["gemini", "openai"]
        widths()
        button("Usage").click()
        expect(page.get_by_text("2 requests", exact=True)).to_be_visible()
        widths()
        button("Providers").click()
        page.get_by_role("button", name="OpenAI Configured", exact=False).click()
        button("Disconnect").click()
        button("Remove credential and profiles").click()
        expect(button("Save connection")).to_be_visible()
        assert not errors, errors
        print(
            browser.version,
            "Local discovery, profile, routing, fresh consent, masked session keys, mock comparison, usage, disconnect, reload, keyboard and four widths passed",
        )
        browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        os.environ["AFTERCODE_DB"] = str(Path(tmp) / "test.db")
        os.environ["AFTERCODE_ARTIFACTS"] = str(Path(tmp) / "artifacts")
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("aftercode.api:app", log_level="error"))
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            for _ in range(250):
                if server.started:
                    break
                time.sleep(0.1)
            exercise(f"http://127.0.0.1:{sock.getsockname()[1]}")
        finally:
            server.should_exit = True
            thread.join(timeout=10)
