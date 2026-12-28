import asyncio
import json
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from aftercode.api import app
from aftercode.bolt import store
from aftercode.bolt.analysis import compare, stats, summarize
from aftercode.bolt.engine import Lab
from aftercode.bolt.measure import metrics
from aftercode.bolt.models import Experiment
from aftercode.bolt.network import Traffic

URL = "http://127.0.0.1:4177/private-route"
FLOW = {"name": "local", "url": URL, "steps": [{"action": "click", "target": "Start"}]}


def group(values, limits=None):
    samples = [
        {
            "status": "Measured",
            "network": [],
            "timeline": {"frames": []},
            "steps": [],
            "heaps": [],
            "metrics": {"load": x, "animations": 0},
        }
        for x in values
    ]
    result = {"signature": "same", "samples": samples}
    summarize(result, limits or {}, len(values))
    return result


class BoltTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, AFTERCODE_DB=os.path.join(temp.name, "test.db"))
        env.start()
        self.addCleanup(env.stop)

    def test_consent_and_limits(self):
        for extra in [
            {"scenario": FLOW},
            {"scenario": FLOW, "approved": True, "cycles": 2},
            {"scenario": {**FLOW, "steps": FLOW["steps"] * 2}, "approved": True},
            {
                "scenario": {
                    **FLOW,
                    "steps": [{"action": "double", "target": "Start"}],
                },
                "approved": True,
            },
            {"scenario": {**FLOW, "url": URL + "x"}, "approved": True},
            {"scenario": {**FLOW, "steps": [{"action": "refresh"}]}, "approved": True},
            {"samples": 2},
            {"warm": True},
            {"devices": ["desktop", "mobile"]},
            {"repeat": True, "samples": 7, "warm": True},
            {"latency_ms": 501},
        ]:
            with self.subTest(extra=extra), self.assertRaises(ValidationError):
                Experiment.model_validate({"url": URL, **extra})
        Experiment.model_validate(
            {
                "url": URL,
                "scenario": FLOW,
                "cycles": 3,
                "approved": True,
                "repeat": True,
            }
        )
        with (
            patch.dict(os.environ, AFTERCODE_STAGING_ORIGINS="https://example.test"),
            self.assertRaises(ValidationError),
        ):
            Experiment(url="https://example.test")

    def test_budget_scope_and_validation(self):
        with TestClient(app) as client:
            path = "/api/bolt/limits"
            data = {"url": URL, "limits": {"load": 10, "cls": 0}}
            self.assertEqual(
                client.post(path + "?save=true", json=data).status_code, 403
            )
            client.headers["x-aftercode"] = "local"
            self.assertEqual(
                client.post(path + "?save=true", json=data).json(), data["limits"]
            )
            self.assertEqual(
                client.post(path, json={"url": URL}).json(), data["limits"]
            )
            self.assertEqual(client.post(path, json={"url": URL + "x"}).json(), {})
            for limits in [{"api": -1}, {"load": True}, {"score": 90}]:
                self.assertEqual(
                    client.post(
                        path + "?save=true", json={**data, "limits": limits}
                    ).status_code,
                    422,
                )
            self.assertEqual(
                client.post(
                    "/api/bolt", json={"url": URL, "scenario": FLOW}
                ).status_code,
                422,
            )
            self.assertEqual(
                client.post(path, json={"url": URL, "project_id": 20}).status_code, 422
            )

    def test_explicit_limits_missing_evidence_and_warnings(self):
        g = group([22, 30, 31], {"load": 27, "interaction": 55})
        self.assertEqual(g["warnings"], [])
        self.assertEqual(g["budgets"]["load"]["result"], "Violation")
        self.assertEqual(g["budgets"]["interaction"]["result"], "Unverified")
        g = group([3000, 3100, 3000], {"load": 3000})
        self.assertEqual(g["budgets"]["load"]["result"], "Within")
        self.assertEqual(g["warnings"][0]["samples"], [1, 2, 3])
        g["samples"][0]["status"] = "Inconclusive"
        summarize(g, {"load": 4000}, 3)
        self.assertFalse(g["complete"])
        self.assertEqual(g["budgets"]["load"]["result"], "Unverified")
        with self.assertRaises(ValueError):
            compare(g, g)

    def test_noise_deltas_and_outliers(self):
        self.assertEqual(stats([2, 3, 3, 4, 100])["outliers"], [100])
        a = group([98, 100, 102])
        for value, label in [
            (103, "Within noise"),
            (70, "Improvement"),
            (2900, "Regression"),
        ]:
            out = compare(a, group([value] * 3))
            m = out["metrics"]["load"]
            self.assertEqual(m["label"], label)
            self.assertEqual(m["percent"], value - 100)
            self.assertEqual(bool(out["new"]), value == 2900)
        self.assertIsNone(compare(group([0]), a)["metrics"]["load"]["percent"])
        self.assertEqual(
            compare(group([1]), a)["metrics"]["load"]["label"], "Insufficient repeats"
        )

    def test_compatible_history_and_retention(self):
        spec = Experiment(url=URL)
        sig = spec.signature("159", "desktop", "cold")
        for version, d, mode in [
            ("160", "desktop", "cold"),
            ("159", "mobile", "cold"),
            ("159", "desktop", "warm"),
        ]:
            self.assertNotEqual(spec.signature(version, d, mode), sig)
        for change in [{"cpu": 2}, {"latency_ms": 20}, {"url": URL + "x"}]:
            self.assertNotEqual(
                spec.model_copy(update=change).signature("159", "desktop", "cold"), sig
            )
        for i in range(32):
            g = group([i] * 3)
            if i == 30:
                g["signature"] = "other"
            store.save(
                {
                    "id": str(i),
                    "started": str(i),
                    "target": "local",
                    "groups": [g],
                    "status": "Measured",
                }
            )
        self.assertEqual(len(store.history()), 30)
        self.assertEqual(store.read("31")["groups"][0]["comparison"]["id"], "29")
        self.assertEqual(store.read("31", "20")["groups"][0]["comparison"]["id"], "20")
        self.assertNotIn("comparison", store.read("31", "30")["groups"][0])

    def test_failed_runner_never_passes_or_leaks(self):
        job = Lab(Experiment(url=URL), {"load": 2})
        with patch.object(
            job, "session", AsyncMock(side_effect=RuntimeError("sensitive payload"))
        ):
            report = asyncio.run(job.execute())
        self.assertEqual(report.status, "inconclusive")
        saved = store.read(job.r.id)
        self.assertEqual(saved["status"], "Incomplete")
        for text in ["private-route", "sensitive payload"]:
            self.assertNotIn(text, json.dumps(saved))

    def test_unsupported_metrics_and_scroll(self):
        data = {
            "load": 11,
            "dom": 10,
            "ttfb": 5,
            "fcp": None,
            "lcp": None,
            "cls": None,
            "nodes": 5,
            "animations": 0,
            "tasks": None,
            "events": None,
            "frames": [[i * 16, 16] for i in range(5)] + [[80, 100]],
            "scrolls": [80],
        }
        rows = [{"kind": "script", "cached": False, "bytes": None}]
        m = metrics(data, rows, [], {})
        for k in [
            "heap",
            "script",
            "event",
            "interaction",
            "smooth",
            "cls",
            "javascript",
            "transfer",
            "tasks",
        ]:
            self.assertNotIn(k, m)
        m = metrics(
            data, rows, [{"action": "scroll", "latency": 100}], {"ScriptDuration": 0.5}
        )
        self.assertEqual(m["scrollDrops"], 5)
        self.assertEqual(m["script"], 500)

    def test_guard_refuses_before_fetch(self):
        from unittest.mock import Mock

        for url, method in [
            (URL, "POST"),
            (URL.replace("4177", "4178"), "GET"),
            ("https://example.test", "GET"),
        ]:
            page = Mock()
            route = AsyncMock()
            route.request = Mock(url=url, method=method, frame=page.main_frame)
            route.request.is_navigation_request.return_value = False
            traffic = Traffic(page, Experiment(url=URL), {}, False)
            asyncio.run(traffic.handle(route))
            route.abort.assert_awaited_once()
            route.fetch.assert_not_awaited()
            self.assertTrue(traffic.notes)
