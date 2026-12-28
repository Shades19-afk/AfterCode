"""Integration checks for explicit consent, evidence, timeouts and history."""

import asyncio
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from aftercode.api import app
from aftercode.audit import evidence as ev
from aftercode.audit import store
from aftercode.audit.engine import Run
from aftercode.audit.models import Audit
from aftercode.scout.models import Config, Report, Result
from aftercode.tesla.discovery import Interface, Survey

URL = "http://127.0.0.1:4161/room/"
FLOW = {"name": "review", "url": URL, "steps": [{"action": "click", "target": "Count"}]}
RULE = {"check": "count_delta", "target": "value"}


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(
            os.environ,
            AFTERCODE_DB=str(self.root / "test.db"),
            AFTERCODE_ARTIFACTS=str(self.root / "shots"),
        )
        env.start()
        self.addCleanup(env.stop)
        self.folder = self.root / "disposable"
        self.folder.mkdir()
        (self.folder / "package.json").write_text(
            '{"scripts":{"test":"must-never-run"}}', encoding="utf8"
        )
        (self.folder / "marker.js").write_text("// TODO hidden source", encoding="utf8")

    def spec(self, **overrides):
        return Audit.model_validate(
            {
                "directory": str(self.folder),
                "modules": ["Atlas", "Sherlock", "Orbit"],
                **overrides,
            }
        )

    def execute(self, spec):
        r = Run(spec)
        asyncio.run(r.execute())
        return store.read(r.report["id"], set())

    def test_scope_validation(self):
        for changes in [
            {"url": "https://example.org/"},
            {"url": URL + "?code=x"},
            {"url": URL + "delete"},
            {"url": URL, "modules": ["SCOUT", "PIXEL"]},
            {"project_id": 1},
            {"devices": ["mobile", "mobile"]},
            {"modules": ["Atlas", "Atlas"]},
            {"url": URL, "scenario": FLOW, "modules": ["SCOUT"]},
            {
                "scenario": FLOW,
                "rule": RULE,
                "approved": True,
                "url": URL + "x",
                "modules": ["Nexus"],
            },
            {
                "url": URL,
                "scenario": {
                    **FLOW,
                    "steps": [{"action": "double", "target": "Count"}],
                },
                "rule": RULE,
                "approved": True,
                "modules": ["Nexus"],
            },
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                self.spec(**changes)
        self.assertEqual(self.spec(modules=["SCOUT", "TESLA"], url=URL).loads, 1)
        self.assertEqual(
            self.spec(
                modules=["SCOUT", "Nexus"],
                url=URL,
                scenario=FLOW,
                approved=True,
                repeat=True,
                rule=RULE,
            ).loads,
            2,
        )

    def test_actual_static_and_log_projection(self):
        report = self.execute(
            self.spec(log="npm ERR! Missing script: build\nBearer confidential-value")
        )
        self.assertTrue(any("build" in item["reason"] for item in report["links"]))
        self.assertEqual(report["status"], "complete")
        raw = json.dumps(report)
        self.assertIn("build.script", raw)
        for value in [
            "confidential-value",
            "must-never-run",
            "hidden source",
            str(self.folder),
            "marker.js",
        ]:
            self.assertNotIn(value, raw)
        self.assertEqual(len(list(self.folder.iterdir())), 2)

    def test_history_partial_and_removed(self):
        first = self.execute(self.spec())
        self.assertEqual(first["status"], "partial")
        self.assertEqual(first["areas"][-1]["status"], "skipped")
        marker = self.folder / "marker.js"
        marker.write_text("export default 1", encoding="utf8")
        after = self.execute(self.spec())
        self.assertEqual(after["comparison"]["absent"][0]["module"], "Sherlock")
        marker.write_bytes(b"x" * 260000)
        partial = self.execute(self.spec())
        change = store.read(partial["id"], set(), first["id"])["comparison"]
        self.assertFalse(change["absent"])
        self.assertEqual(change["unverified"][0]["module"], "Sherlock")
        incompatible = self.execute(self.spec(modules=["Sherlock"]))
        with self.assertRaises(ValueError):
            store.read(incompatible["id"], set(), first["id"])

    def test_shared_read_only_survey(self):
        calls = []

        async def fake(job):
            calls.append(job.read_only)
            job.view = Interface(url=URL, warnings=["untrusted page content"])
            job.r.status = "passed"
            for step in job.r.steps:
                step.status = "passed"
            return job.r

        with patch.object(Survey, "execute", fake):
            report = self.execute(self.spec(modules=["SCOUT", "TESLA"], url=URL))
        self.assertEqual(calls, [True])
        self.assertEqual(
            report["areas"][0]["reference"], report["areas"][1]["reference"]
        )
        self.assertNotIn("untrusted page content", json.dumps(report))

    def test_action_and_outcome_are_separate(self):
        row = Result(
            id="desktop-1",
            viewport="desktop",
            action="click",
            status="failed",
            expected="a",
            actual="private-value",
        )
        report = Report(
            id="r",
            config=Config(url=URL),
            steps=[row],
            message="Nexus count_delta · fail · private-value",
            status="failed",
        )
        scout = ev.area("SCOUT", "desktop", "workflow")
        nexus = ev.area("Nexus", "desktop", "workflow")
        ev.steps(scout, report, True)
        ev.outcome(nexus, report, "count_delta")
        self.assertFalse(scout["findings"])
        self.assertEqual(nexus["findings"][0]["level"], "confirmed")
        self.assertNotIn("private-value", json.dumps([scout, nexus]))
        report.message = ""
        ev.outcome(nexus, report, "count_delta")
        self.assertEqual(nexus["status"], "inconclusive")

    def test_correlation_preserves_both_sources(self):
        a, b = ev.area("SCOUT", "mobile"), ev.area("PIXEL", "mobile")
        ev.add(a, "overflow", "overflow", "230 px")
        ev.add(b, "width", "wrap", "image")
        original = json.dumps([a, b])
        links = ev.correlate([a, b])
        self.assertEqual(len(links), 1)
        self.assertNotEqual(links[0]["from"], links[0]["to"])
        self.assertEqual(original, json.dumps([a, b]))
        b = ev.area("PIXEL", "desktop")
        ev.add(b, "width", "wrap", "image")
        self.assertEqual(ev.correlate([a, b]), [])

    def test_missing_inputs_and_unsupported_profile(self):
        r = self.execute(
            Audit.model_validate({"mode": "Comprehensive", "devices": ["mobile"]})
        )
        self.assertTrue(all(a["status"] == "skipped" for a in r["areas"]))
        r = self.execute(
            self.spec(
                url=URL,
                modules=["Nexus"],
                devices=["mobile"],
                scenario=FLOW,
                approved=True,
                rule=RULE,
            )
        )
        self.assertEqual(r["areas"][0]["status"], "unsupported")

    def test_cancel_during_and_restart(self):
        r = Run(self.spec())

        async def cancel(rows):
            r.stop.set()
            await asyncio.sleep(3)

        with patch.object(r, "perform", cancel):
            asyncio.run(r.execute())
        self.assertEqual(r.report["status"], "cancelled")
        self.assertEqual(
            [a["status"] for a in r.report["areas"]],
            ["inconclusive", "skipped", "skipped"],
        )
        r.report["status"] = "running"
        r.report["areas"][0]["status"] = "running"
        store.save(r.report)
        recovered = store.read(r.report["id"], set())
        self.assertEqual(recovered["status"], "interrupted")
        self.assertEqual(recovered["areas"][0]["status"], "inconclusive")

    def test_launch_cancellation_waits_for_native_cleanup(self):
        run = Run(self.spec(url=URL, modules=["SCOUT"]))
        completed = []

        async def launch(job):
            run.stop.set()
            await asyncio.sleep(0.2)
            self.assertTrue(job.stop.is_set())
            completed.append("closed")
            job.r.status = "cancelled"
            return job.r

        with patch("aftercode.audit.engine.Job.execute", launch):
            asyncio.run(run.execute())
        self.assertEqual(completed, ["closed"])
        self.assertEqual(run.report["status"], "cancelled")
        self.assertEqual(run.report["areas"][0]["status"], "inconclusive")

    def test_budget_prevents_later_work(self):
        run = Run(self.spec(budget_s=5))
        with patch("aftercode.audit.engine.monotonic", side_effect=[0, 6, 6]):
            asyncio.run(run.execute())
        self.assertEqual(run.report["status"], "budget exhausted")
        self.assertTrue(all(a["status"] == "skipped" for a in run.report["areas"]))

    def test_failure_does_not_pass_or_prevent_later_checks(self):
        with patch(
            "aftercode.audit.engine.Atlas.inspect", side_effect=OSError("raw source")
        ):
            r = self.execute(self.spec())
        self.assertEqual(r["areas"][0]["status"], "inconclusive")
        self.assertEqual(r["areas"][1]["status"], "tested")
        self.assertNotIn("raw source", json.dumps(r))

    def test_api_roundtrip(self):
        with TestClient(app) as c:
            self.assertEqual(c.post("/api/audits", json={}).status_code, 403)
            c.headers["X-Aftercode"] = "local"
            project = c.post("/api/projects", json={"path": str(self.folder)}).json()[
                "id"
            ]
            url = "/api/audits"
            self.assertEqual(
                c.post(url, json={"project_id": project + 1}).status_code, 422
            )
            self.assertEqual(c.post(url, content=b"x" * 1048577).status_code, 413)
            key = c.post(url, json={"project_id": project, "mode": "Quick"}).json()[
                "id"
            ]
            for _ in range(80):
                data = c.get(url + "/" + key).json()
                if data["status"] not in ("queued", "running"):
                    break
                time.sleep(0.05)
            self.assertEqual(data["status"], "partial")
            self.assertEqual(data["project"], project)
            self.assertEqual(c.get(url).json()["history"][0]["id"], key)
            self.assertEqual(c.get(url + "/" + key + "?before=" + key).status_code, 409)
            self.assertEqual(c.get(url + "/expired").status_code, 404)
