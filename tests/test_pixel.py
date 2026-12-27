import asyncio
import os
import tempfile
import unittest
from io import BytesIO
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError

from aftercode.api import app
from aftercode.pixel import store
from aftercode.pixel.engine import Matrix
from aftercode.pixel.images import compare, png
from aftercode.pixel.models import Audit, Device, Region
from aftercode.scout.models import Scenario, Step
from examples.pixel.fixtures import serve

PHONE = Device(width=390, height=844)


class PixelTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            patch.dict(
                os.environ, AFTERCODE_DB=root + "/db", AFTERCODE_STAGING_ORIGINS=""
            )
        )
        self.url = "http://localhost"

    def spec(self, **kwargs):
        return Audit(url=self.url, devices=[PHONE], **kwargs)

    def test_guard(self):
        client = TestClient(app)
        self.assertEqual(client.post("/api/pixel", json={}).status_code, 403)
        for config in [
            {"url": "https://example.org"},
            {"repeat": True},
            {"threshold": 100},
            {"devices": [PHONE, PHONE]},
            {"ignore": [Region(x=1, y=2, width=50, height=60)]},
        ]:
            payload = self.spec().model_dump()
            payload.update(config)
            with self.assertRaises(ValidationError):
                Audit.model_validate(payload)
        for action in ("click", "double"):
            scenario = Scenario(
                url=self.url, name="Review", steps=[Step(action=action, target="Add")]
            )
            with self.assertRaises(ValidationError):
                self.spec(scenario=scenario)
            if action == "double":
                with self.assertRaises(ValidationError):
                    self.spec(scenario=scenario, approved=True)
            run = self.spec(scenario=scenario, approved=True, repeat=True)
            self.assertEqual(len(run.workflow().steps), 2 if action == "click" else 1)

    def test_masks_thresholds_and_diff_bounds(self):
        image = Image.new("RGB", (10, 10))
        before = png(image)
        image.putpixel((0, 0), (12, 0, 0))
        image.putpixel((1, 1), (0, 0, 13))
        after = png(image)
        result, heat, issue = compare(before, after, self.spec())
        self.assertEqual(result, {"changed": 1, "compared": 100, "percent": 1})
        self.assertEqual(issue["box"], [1, 1, 1, 1])
        self.assertEqual(Image.open(BytesIO(heat)).getpixel((1, 1)), (255, 35, 121))
        self.assertIsNone(compare(before, after, self.spec(threshold=1))[2])
        for w, total in [(2, 96), (10, 0)]:
            region = Region(x=0, y=0, width=w, height=w)
            result, _, issue = compare(
                before, after, self.spec(ignore=[region, region], ignore_approved=True)
            )
            self.assertEqual(result["compared"], total)
            self.assertIsNone(issue)
            if not total:
                self.assertIsNone(result["percent"])

    def audit(self, spec):
        job = Matrix(spec)
        asyncio.run(job.execute())
        data = store.read(job.r.id)
        self.assertEqual(
            data["status"],
            "Complete",
            data.get("error") or [v["notes"] for v in data["views"]],
        )
        return data["id"], data["views"][0]

    def test_approvals_and_evidence(self):
        self.url = self.enterContext(serve()) + "/bad/layout"
        run, view = self.audit(self.spec())
        self.assertIsNone(view["baseline"])
        self.assertTrue(view["axe"])
        findings = {i["code"]: i for i in view["issues"]}
        self.assertEqual(findings["width"]["classification"], "Warning")
        self.assertIn("nav", findings)
        shot = TestClient(app).get(findings["width"]["screenshot"])
        self.assertEqual(Image.open(BytesIO(shot.content)).size, (390, 844))
        self.assertEqual(store.approve(run, PHONE.key), 1)
        with self.assertRaises(ValueError):
            store.approve(run, PHONE.key)
        second, v = self.audit(self.spec(fit=True))
        self.assertEqual(v["baseline"], 1)
        self.assertEqual(v["diff"]["changed"], 0)
        self.assertEqual(
            next(i for i in v["issues"] if i["code"] == "width")["classification"],
            "Confirmed",
        )
        self.assertEqual(store.approve(second, PHONE.key), 2)
        self.assertEqual(len(store.view_for(run, PHONE.key)["versions"]), 2)
        self.assertIsNone(
            store.latest(store.scope(self.spec(), Device(width=391, height=844)))
        )

    def test_disposable_replay(self):
        self.url = self.enterContext(serve()) + "/ok/repeat"
        scenario = Scenario(
            url=self.url, name="Increment", steps=[Step(action="click", target="Add")]
        )
        run, v = self.audit(
            self.spec(
                scenario=scenario,
                approved=True,
                repeat=True,
                target="counter",
                expected="1",
            )
        )
        self.assertEqual(store.read(run)["actions"], ["click", "click"])
        self.assertIn("text", [i["code"] for i in v["issues"]])

    def test_unavailable_target_incomplete(self):
        self.url = self.enterContext(serve()) + "/ok/forms"
        job = Matrix(self.spec(target="absent", expected="Missing"))
        asyncio.run(job.execute())
        self.assertEqual(job.report["status"], "Incomplete")
        with self.assertRaises(ValueError):
            store.approve(job.r.id, PHONE.key)
