import asyncio
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from aftercode.api import app
from aftercode.nexus import NexusJob, Review, Rule
from aftercode.scout import store
from benchmarks.nexus_pairs import review, site


class NexusIntegration(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            patch.dict(
                os.environ,
                AFTERCODE_DB=root + "/db",
                AFTERCODE_ARTIFACTS=root + "/media",
            )
        )
        self.base = self.enterContext(site())

    def test_approval_and_refresh(self):
        request = review(self.base, "count_delta", "a").model_dump()
        client = TestClient(app, headers={"x-aftercode": "local"})
        self.assertEqual(
            client.post(
                "/api/nexus/runs", json=request | {"approved": False}
            ).status_code,
            422,
        )
        with self.assertRaises(ValidationError):
            Review.model_validate(
                request
                | {"rule": {"check": "persist", "target": "inventory", "record": "a"}}
            )
        with self.assertRaises(ValidationError):
            Rule(check="filter", target="table", value="")

    def test_missing_evidence(self):
        for check in ("count_delta", "persist", "filter"):
            d = review(self.base, check, "b")
            d.rule.target = "absent"
            report = asyncio.run(NexusJob(d).execute())
            self.assertEqual(report.status, "inconclusive", report.message)
            self.assertIn("skip", report.message)

    def test_reviewed_library_run(self):
        with TestClient(app, headers={"x-aftercode": "local"}) as c:
            for variant, expected in [("a", "failed"), ("b", "passed")]:
                request = review(self.base, "count_delta", variant).model_dump()
                scenario = request["scenario"]
                self.assertEqual(
                    c.post(
                        "/api/scout/library", json={"scenario": scenario}
                    ).status_code,
                    200,
                )
                request["scenario"] = c.get("/api/scout/library").json()[0]["scenario"]
                key = c.post("/api/nexus/runs", json=request).json()["id"]
                r = c.get("/api/scout/runs/" + key + "/stream")
                self.assertEqual(r.status_code, 200)
                saved = store.read(key)
                self.assertEqual(saved["status"], expected)
                self.assertIn("Nexus count_delta", saved["message"])
                self.assertEqual(sum(s["action"] == "click" for s in saved["steps"]), 2)
