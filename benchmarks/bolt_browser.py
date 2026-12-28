"""Manual end-to-end verification against a disposable server and database."""

import json
import os
import socket
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from .bolt_lab import fixture


def check(port, base):
    with sync_playwright() as p:
        b = p.chromium.launch(
            channel=None if Path(p.chromium.executable_path).exists() else "chrome"
        )
        page = b.new_page(viewport={"width": 1366, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(15000)
        page.goto(f"http://127.0.0.1:{port}")

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        button("Inspect sample").click()
        button("Issues only").click()
        expect(page.locator(".log").last.locator("details")).to_have_count(4)
        page.reload()
        button("Run again").click()
        button("Issues only").click()
        expect(page.locator(".log").last.locator("details")).to_have_count(4)
        with page.expect_download() as dl:
            page.get_by_role("link", name="JSON").click()
        assert len(json.loads(dl.value.path().read_text(encoding="utf8"))) == 6
        flow = {
            "url": base + "/bad/interaction",
            "name": "Local click",
            "steps": [{"action": "click", "target": "Advance"}],
        }
        assert page.request.post(
            f"http://127.0.0.1:{port}/api/scout/library",
            headers={"X-Aftercode": "local"},
            data={"scenario": flow},
        ).ok
        button("Performance").focus()
        page.keyboard.press("Enter")
        page.get_by_label("Local target").fill(base + "/good/large")
        page.get_by_role("combobox", name="Profile").select_option("both")
        page.get_by_role("combobox", name="Cache").select_option("both")
        page.get_by_label("Added delay").fill("50")
        page.get_by_label("CPU slowdown").select_option("2")
        page.get_by_text("Performance budgets", exact=False).first.click()
        page.get_by_label("Page load ms").fill("1")
        button("Save budgets").click()
        page.get_by_text("Limits saved locally").wait_for()
        measure = button("Measure performance")
        expect(measure).to_be_disabled()
        page.get_by_label("I approve repeated").check()
        measure.click()
        button("mobile · warm").wait_for(timeout=60000)
        button("mobile · warm").click()
        page.get_by_text("Violation", exact=True).wait_for()
        page.get_by_role("button", name="FCP").click()
        for width in (1366, 820, 390, 320):
            page.set_viewport_size({"width": width, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width
            )
        for name in ("JSON", "Markdown"):
            with page.expect_download() as dl:
                button(name).click()
            data = dl.value.path().read_text(encoding="utf8")
            assert "Violation" in data
            if name == "JSON":
                report = json.loads(data)
                assert len(report["groups"]) == 4
                for g in report["groups"]:
                    assert g["complete"] and g["stats"]["hits"]["median"] == int(
                        g["cache"] == "warm"
                    )
                    assert all(
                        k in g["stats"]
                        for k in (
                            "fcp",
                            "lcp",
                            "cls",
                            "cpu",
                            "script",
                            "heap",
                            "frame95",
                        )
                    )
                print(
                    "Warm, mobile, desktop, CPU, delay and exports passed", flush=True
                )
        page.reload()
        button("Performance").click()
        button("mobile · warm").wait_for()
        page.get_by_label("SCOUT workflow").select_option(label="Local click")
        page.get_by_label("Samples", exact=True).fill("3")
        for _ in range(2):
            expect(measure).to_be_disabled()
            page.get_by_label("I approve these").check()
            expect(measure).to_be_disabled()
            page.get_by_label("I approve repeated").check()
            measure.click()
            page.get_by_text("Attempted", exact=False).first.wait_for()
            page.get_by_text("Slow interaction", exact=False).first.wait_for(
                timeout=40000
            )
            expect(measure).to_be_disabled()
            page.locator(".bl-issue summary").last.click()
            print("Interaction inspection passed", flush=True)
        page.get_by_label("Compare against").wait_for(timeout=30000)
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        print("History and comparison passed", b.version)
        for target in ("blocked", "redirected"):
            endpoint = f"http://127.0.0.1:{port}/api/bolt"
            created = page.request.post(
                endpoint,
                headers={"X-Aftercode": "local"},
                data={"url": base + "/bad/" + target},
            )
            assert created.ok
            for _ in range(100):
                result = page.request.get(endpoint + "/" + created.json()["id"]).json()
                if result["status"] != "Running":
                    break
                time.sleep(0.2)
            assert result["status"] == "Incomplete"
            assert not result["groups"][0]["complete"]
            assert "Request blocked" in json.dumps(result)
        print("Write and redirect guards passed")
        b.close()


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as temp,
        fixture() as base,
        socket.socket() as sock,
    ):
        os.environ["AFTERCODE_DB"] = str(Path(temp) / "lab.db")
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config("aftercode.api:app", log_level="error"))
        worker = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.1)
            check(port, base)
        finally:
            server.should_exit = True
            worker.join(timeout=5)
