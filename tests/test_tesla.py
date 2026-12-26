"""Planning tests use synthetic contracts and loopback-only disposable fixtures."""

import asyncio
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from aftercode.api import app
from aftercode.tesla.discovery import safe_link
from aftercode.tesla.planner import Approval
from aftercode.tesla.runtime import Campaign, Selection, Settings, consistency
from examples.scout.server import Demo, ThreadingHTTPServer
from examples.tesla.server import Desk


class Tesla(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            patch.dict(
                os.environ,
                AFTERCODE_DB=str(Path(folder) / "test.db"),
                AFTERCODE_ARTIFACTS=str(Path(folder) / "media"),
                AFTERCODE_STAGING_ORIGINS="",
            )
        )

    def serve(self, handler):
        server = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), handler))
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{server.server_port}"

    def test_constraints(self):
        root = "http://localhost:3000"
        for url in [
            root + "/delete",
            root + "/logout",
            root + "/?password=hidden",
            root + "/checkout",
            root + "@host.invalid/",
            root + "/%41",
            "https://example.org/",
            "javascript:alert(1)",
        ]:
            self.assertFalse(safe_link(url, root))
        for opts in [
            {"max_pages": 0},
            {"max_interactions": 900},
            {"attempts": 6},
            {"profiles": ["bot"]},
            {"budget_s": 0},
        ]:
            with self.assertRaises(ValidationError):
                Settings(url=root, **opts)
        with self.assertRaises(ValidationError):
            Approval.model_validate({"id": "X", "steps": [{"action": "evaluate"}]})

    def test_reproduction_classifications(self):
        fail = {"status": "failed", "step": "desktop-2", "classification": "confirmed"}
        ok = {"status": "passed"}
        self.assertEqual(consistency([fail] * 4), "consistently reproducible")
        self.assertEqual(consistency([fail, ok, fail]), "intermittent")
        self.assertEqual(consistency([fail, ok, ok]), "not reproduced")
        self.assertEqual(
            consistency([fail, fail | {"step": "mobile-3"}]), "inconclusive"
        )
        self.assertEqual(
            consistency([fail, {"status": "error"}]), "infrastructure failure"
        )
        self.assertEqual(consistency([fail]), "inconclusive")

    def test_graph_and_budget(self):
        url = self.serve(Desk) + "/fixed/"
        batch = Campaign(
            Settings(
                url=url,
                max_pages=5,
                profiles=[
                    "normal",
                    "mobile",
                    "keyboard",
                    "impatient",
                    "poor network",
                    "non-technical",
                ],
                timeout_ms=2500,
                max_interactions=4,
            )
        )
        asyncio.run(batch.execute())
        self.assertEqual(len(batch.pages), 2)
        self.assertEqual(len(batch.baselines), 2)
        self.assertEqual(batch.spent, 4)  # Two pages at two viewport sizes.
        self.assertEqual(len(batch.cases), len({c.id for c in batch.cases}))
        self.assertTrue(
            {c.kind for c in batch.cases}
            >= {
                "navigate",
                "toggle",
                "mobile_menu",
                "search",
                "empty_search",
                "invalid",
                "required",
                "tab",
                "dialog",
                "repeat",
                "recovery",
                "range_min",
                "range_max",
                "filter_reset",
            }
        )
        self.assertTrue(
            all(
                c.review or any(s.action.startswith("assert") for s in c.scenario.steps)
                for c in batch.cases
            )
        )
        self.assertFalse(batch.results)
        case = next(c for c in batch.cases if c.kind == "repeat")
        with self.assertRaises(ValueError):
            batch.resolve(
                Approval(id=case.id, disposable=True, expected="Ready", repeat=True)
            )
        link = next(c for c in batch.cases if c.kind == "mobile_navigation")
        batch.prepare(Selection(approved=[Approval(id=link.id, disposable=True)]))
        asyncio.run(batch.execute())
        self.assertIn("Budget", batch.notice)
        self.assertEqual(batch.snapshot()["coverage"]["tested"], 0)

    def test_review_api(self):
        url = self.serve(Demo) + "/broken/"
        path = "/api/tesla"
        with TestClient(app, headers={"X-Aftercode": "local"}) as client:
            self.assertEqual(
                client.post(
                    path + "/discover", json={"url": "https://example.org"}
                ).status_code,
                422,
            )
            key = client.post(
                path + "/discover",
                json={"url": url, "max_pages": 1, "timeout_ms": 1800, "attempts": 1},
            ).json()["id"]
            route = path + "/" + key

            def wait():
                for _ in range(300):
                    data = client.get(route).json()
                    if not data["busy"]:
                        return data
                    time.sleep(0.15)
                self.fail("Timed out")

            data = wait()
            case = next(c for c in data["cases"] if c["kind"] == "submit")
            self.assertTrue(case["review"])
            choice = {"id": case["id"], "persist": True}
            for invalid in (choice, choice | {"expected": "Profile saved"}):
                self.assertEqual(
                    client.post(
                        route + "/execute", json={"approved": [invalid]}
                    ).status_code,
                    400,
                )
            choice.update(expected="Profile saved", disposable=True, repeat=True)
            export = client.post(route + "/export", json=choice).json()
            self.assertIn("page.reload", export["typescript"])
            self.assertIn("developer", export["markdown"])
            self.assertEqual(export["scenario"]["steps"][0]["action"], "assert_absent")
            client.post(route + "/execute", json={"approved": [choice]})
            result = wait()
            failure = result["results"][case["id"]]
            self.assertEqual(failure["classification"], "confirmed")
            self.assertEqual(failure["consistency"], "consistently reproducible")
            self.assertEqual(len({item["run"] for item in failure["attempts"]}), 2)
            self.assertTrue(all(item["screenshot"] for item in failure["attempts"]))
            self.assertEqual(result["coverage"]["tested"], 2)
            self.assertEqual(
                client.post(
                    route + "/execute", json={"approved": [choice, choice]}
                ).status_code,
                400,
            )

    def test_pause_cancel(self):
        url = self.serve(Desk) + "/fixed/"
        c = Campaign(Settings(url=url))

        async def stop():
            c.paused.set()
            task = asyncio.create_task(c.execute())
            for _ in range(150):
                if c.child and c.child.r.status == "paused":
                    break
                await asyncio.sleep(0.1)
            self.assertTrue(c.child and c.child.r.status == "paused")
            c.stop.set()
            await task

        asyncio.run(stop())
        self.assertEqual(c.phase, "stopped")
        self.assertFalse(c.results)
        self.assertIsNone(c.child)
