"""Refresh public screenshots with a disposable loopback dashboard only."""

import asyncio
import json
import os
import socket
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

import uvicorn
from playwright.sync_api import sync_playwright

dest = Path(__file__).resolve().parent / "media" / "product"
dest.mkdir(exist_ok=True)


async def local_double(*args):
    await asyncio.sleep(0.25)
    return '{"before":"count + rate","after":"count * rate"}'


def capture(root, url):
    project = root / "crates"
    project.mkdir()
    (project / "quote.ts").write_text(
        "export function crateTotal(count: number, rate: number) {\n  return count + rate;\n}\n"
    )
    (project / "quote.test.ts").write_text(
        "import {crateTotal} from './quote';\nexpect(crateTotal(2,3)).toBe(6);\n"
    )
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("CHROME_BIN") or None)
        p = b.new_page(
            viewport={"width": 1366, "height": 850},
            color_scheme="dark",
            reduced_motion="reduce",
        )
        p.set_default_timeout(16000)
        btn = lambda label: p.get_by_role("button", name=label, exact=True)

        def shot(slug):
            p.wait_for_timeout(500)
            p.evaluate("document.fonts.ready")
            sensitive = (
                p.locator("body *:not(:has(*))")
                .filter(has_text=str(root))
                .or_(p.locator("body *:not(:has(*))").filter(has_text=str(Path.cwd())))
            )
            p.screenshot(
                path=dest / f"{slug}.png", mask=[sensitive], mask_color="#33363d"
            )
            print(slug, flush=True)

        def go(key):
            p.goto(url + "/#/" + key)
            p.wait_for_timeout(550)
            p.locator("main").first.wait_for()
            p.evaluate("scrollTo(0,0)")

        for route in [
            "overview",
            "projects",
            "auto",
            "live",
            "nexus",
            "library",
            "pixel",
            "bolt",
            "ai",
            "preferences",
            "environment",
            "help",
        ]:
            go(route)
            shot(route)
        go("audit")
        btn("Use built-in sample").click()
        btn("Start audit").click()
        p.locator(".issue").first.wait_for()
        btn("Investigate").click()
        btn("Engineer").wait_for()
        btn("Engineer").click()
        btn("Engineer").evaluate("e=>e.scrollIntoView({block:'start'})")
        shot("watson")
        btn("Mission Control").click()
        btn("AI Evaluation").click()
        p.locator(".ae-body button").first.wait_for()
        p.locator(".ae-body").evaluate("e=>e.scrollIntoView()")
        shot("evaluation")
        go("reports")
        shot("reports")
        res = p.request.post(
            url + "/api/projects",
            headers={"X-Aftercode": "local"},
            data={"path": str(project)},
        )
        assert res.ok
        p.reload()
        go("code")
        btn("Index project").click()
        p.locator(".ci-source pre").first.wait_for()
        p.locator(".ci-source pre").first.evaluate(
            "e=>e.scrollIntoView({block:'center'})"
        )
        shot("code")
        btn("Repair Proposals").click()
        for label, value in [
            ("Relative file", "quote.ts"),
            ("Symbol or selector", "crateTotal"),
            (
                "Reproduction",
                "Adding crates changes the bill by one regardless of price",
            ),
            ("Intended behavior", "Bill the unit rate for every crate in the order"),
            ("Regression check", "Check an empty order has zero cost"),
        ]:
            p.get_by_label(label).fill(value)
        btn("Review eligibility").click()
        p.get_by_label("Share these excerpts").check()
        p.get_by_label("Prepare isolated").check()
        btn("Generate proposal").click()
        p.locator(".fg-add").first.wait_for()
        p.locator(".fg-add").first.evaluate("e=>e.scrollIntoView({block:'center'})")
        shot("forge")
        for name in ("profile", "note"):
            for variant in ("broken", "fixed"):
                target = url + "/api/audits/workspace/sample/" + variant + "/"
                scenario = json.loads(Path(f"examples/scout/{name}.json").read_text())
                scenario["url"] = target
                res = p.request.post(
                    url + "/api/scout/runs",
                    headers={"X-Aftercode": "local"},
                    data={
                        "url": target,
                        "viewport": "desktop",
                        "scenario": scenario,
                        "timeout_ms": 2000,
                        "budget_s": 25,
                    },
                )
                assert res.ok, res.text()
                for _ in range(150):
                    run = p.request.get(
                        url + "/api/scout/runs/" + res.json()["id"]
                    ).json()
                    if run["status"] not in {"queued", "running", "paused"}:
                        break
                    time.sleep(0.25)
                assert run["status"] == (
                    "failed" if variant == "broken" else "passed"
                ), run["message"]
                assert (
                    run["steps"][-1]["action"] == "assert_text"
                    and run["steps"][-1]["status"] == run["status"]
                )
                summary = {
                    "scenario": scenario["name"],
                    "variant": variant,
                    "status": run["status"],
                    "steps": [
                        {
                            k: s[k]
                            for k in ["action", "status", "duration_ms", "expected"]
                        }
                        for s in run["steps"]
                    ],
                }
                (dest / f"{name}-{variant}.json").write_text(
                    json.dumps(summary, indent=2) + "\n"
                )
                print(summary, flush=True)
        b.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        root = Path(tmp)
        os.environ["AFTERCODE_DB"] = str(root / "qa.db")
        os.environ["AFTERCODE_ARTIFACTS"] = str(root / "media")
        sock.bind(("127.0.0.1", 0))
        with patch("aftercode.forge.routes.Adapter.generate", local_double):
            server = uvicorn.Server(
                uvicorn.Config("aftercode.api:app", log_level="error")
            )
            worker = threading.Thread(
                target=server.run, kwargs={"sockets": [sock]}, daemon=True
            )
            worker.start()
            try:
                while not server.started and worker.is_alive():
                    time.sleep(0.1)
                capture(root, f"http://127.0.0.1:{sock.getsockname()[1]}")
            finally:
                server.should_exit = True
                worker.join(timeout=5)
