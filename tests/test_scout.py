import asyncio
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from aftercode.api import app
from aftercode.scout import store
from aftercode.scout.engine import Job
from aftercode.scout.models import Config, Scenario, Step
from examples.scout.server import Demo, ThreadingHTTPServer


class Scout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Demo)
        cls.base = f"http://127.0.0.1:{server.server_port}"
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()

    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            patch.dict(
                os.environ,
                AFTERCODE_DB=root + "/db",
                AFTERCODE_ARTIFACTS=root + "/media",
                AFTERCODE_STAGING_ORIGINS="",
                AFTERCODE_KEEP_RUNS="20",
                AFTERCODE_ARTIFACT_MB="500",
            )
        )
        self.url = self.base + "/fixed/"

    def scenario(self, name, mode="fixed"):
        data = json.loads(Path(f"examples/scout/{name}.json").read_text())
        return Scenario.model_validate(data | {"url": self.base + "/" + mode + "/"})

    def test_boundaries(self):
        for url in (
            "javascript:alert(1)",
            "http://localhost@other.test",
            "https://example.org",
            "http://localhost?token=hidden",
        ):
            with self.assertRaises(ValidationError):
                Config(url=url)
        with patch.dict(os.environ, AFTERCODE_STAGING_ORIGINS="https://example.org"):
            Config(url="https://example.org/preview")
        for data in (
            {"action": "evaluate"},
            {"action": "navigate", "value": "//other.test"},
            {"action": "fill", "target": "Password", "value": "private"},
            {"action": "upload", "target": "file", "path": "local.txt"},
            {"action": "click", "target": "Pay now"},
            {"action": "wait"},
            {"action": "press", "target": "Button", "value": "Control+V"},
        ):
            with self.assertRaises(ValidationError):
                Step.model_validate(data)

    def test_read_only_browser_policy(self):
        writes = []

        class Probe(Demo):
            def do_GET(self):
                if self.path == "/":
                    self.reply(
                        200,
                        "text/html",
                        b'<link rel="icon" href="data:,"><title>Policy</title><img src="/redirect" alt=""><script>fetch("/save",{method:"POST"});console.warn("Synthetic warning")</script>',
                    )
                elif self.path == "/redirect":
                    self.send_response(302)
                    self.send_header(
                        "Location",
                        f"http://localhost:{self.server.server_port}/outside",
                    )
                    self.end_headers()
                else:
                    writes.append(self.path)
                    self.reply(200, "text/plain", b"")

            def do_POST(self):
                writes.append(self.path)
                self.reply(200, "text/plain", b"")

        with ThreadingHTTPServer(("127.0.0.1", 0), Probe) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                result = asyncio.run(
                    Job(
                        Config(
                            url=f"http://127.0.0.1:{server.server_port}/",
                            viewport="desktop",
                        )
                    ).execute()
                )
            finally:
                server.shutdown()
        self.assertEqual(writes, [])
        self.assertEqual(sum(e.kind == "blocked" for e in result.events), 2)
        self.assertTrue(any(e.kind == "console warning" for e in result.events))
        self.assertEqual(
            next(s for s in result.steps if s.action == "requests").status,
            "inconclusive",
        )

    def test_baselines(self):
        for mode in ("broken", "fixed"):
            r = asyncio.run(Job(Config(url=self.base + "/" + mode + "/")).execute())
            self.assertEqual(
                r.status, "failed" if mode == "broken" else "passed", r.message
            )
            self.assertEqual(len(r.steps), 18)
            if mode == "broken":
                for size in ("desktop", "mobile"):
                    self.assertEqual(
                        {
                            s.action
                            for s in r.steps
                            if s.viewport == size and s.status == "failed"
                        },
                        {"exceptions", "requests", "images"},
                    )
                self.assertEqual(
                    [(s.viewport, s.action) for s in r.steps if s.status == "warning"],
                    [("mobile", "overflow")],
                )
                for status in ("404", "503"):
                    self.assertTrue(any(status in e.message for e in r.events))
            else:
                self.assertTrue(all(s.status == "passed" for s in r.steps))
            self.assertEqual(store.read(r.id)["status"], r.status)
        self.assertEqual(len(store.history()), 2)

    def test_demo_matrix(self):
        for mode in ("broken", "fixed"):
            for name in ("note", "profile", "inventory", "control"):
                with self.subTest(mode=mode, scenario=name):
                    sc = self.scenario(name, mode)
                    record = name == "control" and mode == "fixed"
                    r = asyncio.run(
                        Job(
                            Config(
                                url=sc.url,
                                scenario=sc,
                                timeout_ms=2000,
                                viewport="desktop",
                                trace=record,
                                video=record,
                            )
                        ).execute()
                    )
                    expected = (
                        "passed" if mode == "fixed" or name == "control" else "failed"
                    )
                    self.assertEqual(
                        r.status,
                        expected,
                        [(s.id, s.actual) for s in r.steps] + [r.message],
                    )
                    root = store.directory(r.id)
                    if expected == "failed":
                        failure = r.steps[-1]
                        self.assertEqual(
                            (failure.action, failure.status), ("assert_text", "failed")
                        )
                        self.assertTrue(
                            failure.at and failure.url and failure.screenshot
                        )
                        self.assertTrue(
                            (root / failure.screenshot)
                            .read_bytes()
                            .startswith(b"\xff\xd8")
                        )
                    if record:
                        with zipfile.ZipFile(root / "desktop.zip") as z:
                            self.assertIn(b'"before"', z.read("trace.trace"))
                            self.assertFalse(z.read("trace.network"))
                        self.assertGreater((root / "desktop.webm").stat().st_size, 0)
                        store.remove(r.id)
                        self.assertFalse(store.read(r.id)["artifacts"])
                        self.assertFalse(root.exists())

    def test_navigation_and_retention(self):
        steps = [
            Step(action="navigate", value="/broken/"),
            Step(action="assert_url", value="/broken/"),
            Step(action="back"),
            Step(action="assert_url", value="/fixed/"),
            Step(action="scroll", value="100"),
            Step(action="wait", target="Add note"),
            Step(action="assert_visible", target="Add note"),
        ]
        sc = Scenario(name="Navigation", url=self.url, steps=steps)
        with patch.dict(os.environ, AFTERCODE_KEEP_RUNS="0"):
            r = asyncio.run(
                Job(Config(url=self.url, scenario=sc, viewport="tablet")).execute()
            )
        self.assertEqual(r.status, "passed", r.message)
        self.assertFalse(store.read(r.id)["artifacts"])

    def test_limits(self):
        sc = Scenario(
            name="Timeout",
            url=self.url,
            steps=[
                Step(action="wait", target="Absent"),
                Step(action="click", target="Add note"),
            ],
        )
        job = Job(
            Config(url=self.url, scenario=sc, viewport="desktop", timeout_ms=3000)
        )
        sc.steps[0].timeout_ms = 400
        r = asyncio.run(job.execute())
        self.assertEqual([s.status for s in r.steps], ["passed", "failed", "skipped"])
        sc.steps[0].timeout_ms = 20000
        r = asyncio.run(Job(Config(url=self.url, scenario=sc, budget_s=3)).execute())
        self.assertEqual(r.status, "error")
        self.assertIn("budget", r.message)

    def test_api(self):
        with TestClient(app, headers={"X-Aftercode": "local"}) as client:
            route = "/api/scout"
            data = {"scenario": self.scenario("control").model_dump()}
            key = client.post(route + "/library", json=data).json()["id"]
            data["scenario"]["name"] = "Edited"
            self.assertEqual(
                client.post(route + f"/library?key={key}", json=data).status_code, 200
            )
            self.assertEqual(
                client.get(route + "/library").json()[0]["scenario"]["name"], "Edited"
            )
            self.assertEqual(
                client.post(
                    route + "/runs", json={"url": "https://invalid.example"}
                ).status_code,
                422,
            )
            run = client.post(route + "/runs", json={"url": self.url}).json()["id"]
            path = route + "/runs/" + run
            client.post(path + "/pause")
            import time

            for _ in range(200):
                state = client.get(path).json()["status"]
                if state == "paused":
                    break
                time.sleep(0.05)
            self.assertEqual(state, "paused")
            client.post(path + "/resume")
            time.sleep(0.2)
            client.post(path + "/stop")
            events = client.get(path + "/stream").text.splitlines()
            self.assertEqual(json.loads(events[-1])["status"], "cancelled")
            self.assertEqual(store.read(run)["status"], "cancelled")
            self.assertTrue(
                all(
                    s["status"] not in ("pending", "running")
                    for s in store.read(run)["steps"]
                )
            )

    def test_cli(self):
        args = [
            sys.executable,
            "-m",
            "aftercode",
            "test",
            "--json",
            "--scenario",
            "examples/scout/note.json",
            "--timeout-ms",
            "2000",
            "--url",
        ]
        for mode, code in (("fixed", 0), ("broken", 1)):
            result = subprocess.run(
                [*args, self.base + "/" + mode + "/"],
                check=False,
                capture_output=True,
                timeout=40,
            )
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertEqual(
                json.loads(result.stdout)["status"], "failed" if code else "passed"
            )
        self.assertEqual(
            subprocess.run(
                [*args, "invalid"], check=False, capture_output=True
            ).returncode,
            2,
        )
