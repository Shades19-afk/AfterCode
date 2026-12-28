"""Disposable mission and provider tests. No installed inference service required."""

import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from pydantic import ValidationError

from aftercode.atlas.contracts import (
    Control,
    Inference,
    Proposal,
    Settings,
    validate_proposal,
)
from aftercode.atlas.provider import CACHE, HTTPProvider, Unavailable, endpoint, propose
from aftercode.atlas.registry import registry
from aftercode.atlas.scheduler import recover
from aftercode.audit import store
from aftercode.audit.engine import Run
from aftercode.audit.models import Audit
from aftercode.audit.routes import report

ITEM = {
    "id": "sherlock",
    "objective": "investigate",
    "capability": "markers",
    "evidence": ["e1"],
    "expected_output": "observations",
    "dependencies": [],
    "seconds": 2,
    "approval": "scope",
    "completion": "record_evidence",
}
PLAN = json.dumps({"tasks": [ITEM]})
AI = {"mode": "assisted", "inference": {"model": "fixture", "share": True}}


class MockProvider:
    def __init__(self, content=PLAN):
        self.content = content
        self.closed = False
        self.calls = 0

    async def models(self):
        return ["fixture"]

    async def close(self):
        self.closed = True

    async def generate(self, config, prompt, progress):
        self.calls += 1
        self.prompt = prompt
        if self.content is None:
            raise Unavailable("private server diagnostic")
        if self.content == "wait":
            await asyncio.sleep(20)
        progress.update(input_tokens=25, output_tokens=20)
        return self.content


class Missions(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        env = patch.dict(os.environ, AFTERCODE_DB=str(root / "runs.db"))
        env.start()
        self.addCleanup(env.stop)
        project = root / "secret-folder"
        project.mkdir()
        (project / "package.json").write_text(
            '{"scripts":{"test":"never-run"}}', encoding="utf8"
        )
        (project / "marker.py").write_text("# TODO private-code", encoding="utf8")
        self.spec = Audit(
            directory=str(project), modules=["Atlas", "Sherlock"], budget_s=10
        )

    def job(self, **config):
        return Run(self.spec, Settings.model_validate(config))

    async def until(self, condition):
        async with asyncio.timeout(3):
            while not condition():
                await asyncio.sleep(0.01)

    def test_registry_and_cycles(self):
        self.assertEqual(len(registry.modules), 8)
        for a in registry.agents.values():
            self.assertTrue(
                a.input_schema["properties"] and a.output_schema["properties"]
            )
        for items in [
            [
                {"id": "project", "after": ["sherlock"]},
                {"id": "sherlock", "after": ["project"]},
            ],
            [{"id": "orbit"}],
            [{"id": "project"}] * 2,
            [{"id": "project", "after": ["project"]}],
        ]:
            with self.subTest(items=items), self.assertRaises(ValueError):
                self.job(mode="custom", custom=items)

    def test_untrusted_proposal(self):
        tasks = self.job().mission.tasks
        for change in [
            {"id": "shell"},
            {"arguments": "cmd"},
            {"seconds": "1"},
            {"seconds": 11},
            {"capability": "execute"},
            {"approval": "reviewed"},
            {"dependencies": ["sherlock"]},
            {"evidence": ["unknown"]},
            {"evidence": ["e1", "e1"]},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_proposal(
                    Proposal.model_validate({"tasks": [{**ITEM, **change}]}),
                    tasks,
                    {"e1"},
                    10,
                )
        with self.assertRaises(ValueError):
            validate_proposal(
                Proposal.model_validate({"tasks": [ITEM, ITEM]}), tasks, {"e1"}, 10
            )
        self.assertEqual(tasks[1].priority, 5)

    async def test_pause_resume_review_dependency_and_recovery(self):
        r = self.job(
            mode="custom",
            parallel=2,
            custom=[
                {"id": "project", "review": True},
                {"id": "sherlock", "after": ["project"]},
            ],
        )
        m = r.mission
        self.assertFalse(m.submit(Control(action="approve", task="project")))
        worker = asyncio.create_task(r.execute())
        await self.until(lambda: m.tasks[0].state == "approval")
        self.assertTrue(m.submit(Control(action="pause")))
        await self.until(lambda: m.paused)
        snapshot = recover(store.read(r.report["id"], set()))
        self.assertEqual(snapshot["status"], "interrupted")
        self.assertEqual(
            {t["state"] for t in snapshot["mission"]["tasks"]}, {"interrupted"}
        )
        self.assertTrue(m.submit(Control(action="approve", task="project")))
        await self.until(lambda: m.tasks[0].state == "queued")
        self.assertEqual(m.count, 0)
        self.assertTrue(m.submit(Control(action="resume")))
        await worker
        self.assertEqual(r.report["status"], "complete")
        self.assertIn(m.tasks[0].outputs[0], m.tasks[1].inputs)
        self.assertEqual(m.peak, 1)
        self.assertTrue(all(e["sequence"] == i for i, e in enumerate(m.events, 1)))

    async def test_parallel_limits_priorities(self):
        spec = self.spec.model_copy(
            update={"modules": ["Atlas", "Sherlock", "Orbit"], "log": "Error TS2345"}
        )
        r = Run(
            spec,
            Settings.model_validate(
                {
                    "parallel": 2,
                    "memory_mib": 128,
                    "mode": "custom",
                    "custom": [{"id": "orbit", "priority": 10}],
                }
            ),
        )
        order = []

        async def perform(rows):
            order.append(rows[0]["module"])
            await asyncio.sleep(0.05)
            rows[0]["status"] = "tested"

        with patch.object(r, "perform", perform):
            await r.execute()
        self.assertEqual(order[0], "Orbit")
        self.assertEqual(r.mission.peak, 2)
        self.assertLessEqual(r.mission.reserved_peak, 128)

    async def test_browser_serial_even_with_parallel_slots(self):
        spec = Audit(
            modules=["SCOUT", "BOLT", "PIXEL"],
            url="http://127.0.0.1:4177/",
            repeat=True,
        )
        r = Run(spec, Settings(parallel=4, memory_mib=4096))

        async def perform(rows):
            await asyncio.sleep(0.01)
            rows[0]["status"] = "tested"

        with patch.object(r, "perform", perform):
            await r.execute()
        self.assertEqual(r.mission.peak, 1)
        self.assertEqual(r.mission.count, 3)

    async def test_timeout_isolated(self):
        r = self.job(timeout=1, parallel=2)

        async def perform(rows):
            if rows[0]["module"] == "Atlas":
                await asyncio.sleep(10)
            rows[0]["status"] = "tested"

        with patch.object(r, "perform", perform):
            await asyncio.wait_for(r.execute(), 3)
        self.assertEqual(r.report["status"], "partial")
        self.assertIn("timed out", r.mission.tasks[0].decision)
        self.assertEqual(r.mission.tasks[1].state, "completed")

    async def test_failure_blocks_dependents(self):
        r = self.job(
            mode="custom", custom=[{"id": "sherlock", "after": ["project"]}], retries=1
        )
        with patch.object(r, "perform", side_effect=OSError("secret")) as op:
            await r.execute()
        self.assertEqual(op.await_count, 2)
        self.assertEqual([t.state for t in r.mission.tasks], ["failed", "skipped"])
        self.assertNotIn("secret", json.dumps(r.report))

    async def test_task_and_memory_caps(self):
        for config in [{"memory_mib": 32}, {"max_tasks": 1}]:
            r = self.job(**config)
            await r.execute()
            self.assertEqual(r.mission.count, 1)
            self.assertEqual(r.mission.tasks[1].state, "skipped")

    async def test_cancel_task_only(self):
        r = self.job()

        async def perform(rows):
            if rows[0]["module"] == "Atlas":
                await asyncio.sleep(10)
            rows[0]["status"] = "tested"

        with patch.object(r, "perform", perform):
            work = asyncio.create_task(r.execute())
            await self.until(lambda: r.mission.count == 1)
            self.assertTrue(
                r.mission.submit(Control(action="cancel-task", task="project"))
            )
            await asyncio.wait_for(work, 2)
        self.assertEqual([t.state for t in r.mission.tasks], ["cancelled", "completed"])

    async def test_approved_and_rejected_ai_plan(self):
        for action in ["approve", "reject"]:
            mock = MockProvider()
            r = self.job(**AI)
            m = r.mission
            with patch("aftercode.atlas.provider.HTTPProvider", return_value=mock):
                worker = asyncio.create_task(r.execute())
                await self.until(lambda m=m: m.planner.state == "approval")
                self.assertTrue(all(t.attempts == 0 for t in m.tasks))
                self.assertTrue(m.submit(Control(action=action, task="planner")))
                await worker
            self.assertTrue(mock.closed)
            self.assertNotIn("secret-folder", mock.prompt)
            self.assertNotIn("private-code", mock.prompt)
            self.assertEqual(m.progress["output_tokens"], 20)
            self.assertEqual(
                [e["task"] for e in m.events if e["kind"] == "execution_started"][1],
                "sherlock" if action == "approve" else "project",
            )
            self.assertEqual(m.tasks[1].timeout, 2 if action == "approve" else 10)

    async def test_malformed_unknown_and_missing_provider_fallback(self):
        for data in ["not json", PLAN.replace("e1", "e999"), None]:
            mock = MockProvider(data)
            r = self.job(**AI)
            with patch("aftercode.atlas.provider.HTTPProvider", return_value=mock):
                await r.execute()
            self.assertTrue(mock.closed)
            self.assertEqual(r.mission.progress["status"], "fallback")
            self.assertEqual(r.report["status"], "complete")
            self.assertNotIn("private server", json.dumps(r.report))

    async def test_cancel_stream_and_cleanup(self):
        mock = MockProvider("wait")
        r = self.job(**AI)
        with patch("aftercode.atlas.provider.HTTPProvider", return_value=mock):
            worker = asyncio.create_task(r.execute())
            await self.until(lambda: mock.calls)
            r.stop.set()
            await asyncio.wait_for(worker, 1)
        self.assertTrue(mock.closed)
        self.assertEqual(r.report["status"], "cancelled")
        self.assertEqual(r.mission.count, 1)

    async def test_prepare_is_local_with_historical_refs(self):
        with patch("aftercode.atlas.provider.HTTPProvider") as p:
            await self.job().execute()
            r = self.job(mode="prepare")
            await r.execute()
            p.assert_not_called()
        m = r.report["mission"]
        self.assertTrue(m["brief"])
        self.assertTrue(
            any(
                e["type"] == "history" and e["source"] == "sherlock"
                for e in m["evidence"]
            )
        )
        self.assertNotIn("private-code", json.dumps(m))

    async def test_unavailable_ollama_and_empty_install(self):
        config = Inference(model="fixture", share=True, retries=1)
        for handler in [
            lambda _: httpx.Response(200, json={"models": []}),
            lambda _: httpx.Response(
                200, json={"models": [{"name": "fixture", "remote_host": "external"}]}
            ),
        ]:
            with self.assertRaises(Unavailable):
                await propose(
                    config,
                    self.job().mission.tasks,
                    [],
                    10,
                    {},
                    HTTPProvider(config, httpx.MockTransport(handler)),
                )

        def offline(request):
            raise httpx.ConnectError("offline")

        stats = {}
        with self.assertRaises(Unavailable):
            await propose(
                config,
                self.job().mission.tasks,
                [],
                10,
                stats,
                HTTPProvider(config, httpx.MockTransport(offline)),
            )
        self.assertEqual(stats["attempts"], 2)

    async def test_inference_slot_is_global(self):
        m = self.job().mission
        records = list(m.index.records.values())
        c = Inference(model="fixture", share=True)
        started = asyncio.Event()
        release = asyncio.Event()

        class Held(MockProvider):
            async def generate(self, config, prompt, progress):
                started.set()
                await release.wait()
                return PLAN

        other = MockProvider()
        first = asyncio.create_task(propose(c, m.tasks, records, 10, {}, Held()))
        await asyncio.wait_for(started.wait(), 1)
        second = asyncio.create_task(propose(c, m.tasks, records, 10, {}, other))
        await asyncio.sleep(0.1)
        self.assertEqual(other.calls, 0)
        release.set()
        await asyncio.gather(first, second)
        self.assertEqual(other.calls, 1)

    async def test_planner_timeout_and_reserved_fallback(self):
        with patch(
            "aftercode.atlas.provider.HTTPProvider", return_value=MockProvider("wait")
        ) as provider:
            r = self.job(**AI, timeout=1)
            await asyncio.wait_for(r.execute(), 4)
            self.assertEqual(r.mission.planner.decision, "Task timed out")
            self.assertEqual(r.report["status"], "complete")
            r = self.job(**AI, max_tasks=2)
            await r.execute()
            self.assertEqual(provider.call_count, 1)
            self.assertEqual(r.report["status"], "complete")

    async def test_context_and_output_limits(self):
        m = self.job().mission
        mock = MockProvider()
        c = Inference(model="fixture", share=True, context=1024, output=512)
        with self.assertRaises(Unavailable):
            await propose(c, m.tasks, [], 10, {}, mock)
        self.assertEqual(mock.calls, 0)

        class Over(MockProvider):
            async def generate(self, config, prompt, progress):
                progress["output_tokens"] = 9999
                return PLAN

        with self.assertRaises(Unavailable):
            await propose(
                Inference(model="fixture", share=True),
                m.tasks,
                list(m.index.records.values()),
                10,
                {},
                Over(),
            )

    async def test_cached_proposal_is_validated_and_copied(self):
        m = self.job().mission
        c = Inference(model="test-cache", share=True, cache=True)
        mock = MockProvider()
        records = list(m.index.records.values())
        self.addCleanup(CACHE.clear)
        with patch("aftercode.atlas.provider.HTTPProvider", return_value=mock):
            first = await propose(c, m.tasks, records, 10, {})
            first.tasks.clear()
            stats = {}
            second = await propose(c, m.tasks, records, 10, stats)
        self.assertTrue(stats["cached"])
        self.assertEqual(mock.calls, 1)
        self.assertEqual(second.tasks[0].id, "sherlock")

    async def test_orphan_checkpoint_persisted_once(self):
        r = self.job()
        store.save(r.report)
        first = await report(r.report["id"])
        second = await report(r.report["id"])
        self.assertEqual(first["mission"]["events"], second["mission"]["events"])
        self.assertEqual(first["status"], "interrupted")
        self.assertEqual(second["mission"]["events"][-1]["kind"], "interrupted")
        self.assertFalse(second["mission"]["resources"]["active"])

    async def test_external_opt_in_and_stream(self):
        with self.assertRaises(ValidationError):
            Inference(kind="compatible", model="fixture", share=True)
        config = Inference(
            kind="compatible", external=True, model="fixture", share=True
        )
        with (
            patch.dict(os.environ, AFTERCODE_AI_BASE_URL="http://example.invalid/v1"),
            self.assertRaises(Unavailable),
        ):
            endpoint(config)

        def handler(req):
            self.assertEqual(req.headers["authorization"], "Bearer fixture-token")
            if req.url.path.endswith("/models"):
                return httpx.Response(200, json={"data": [{"id": "fixture"}]})
            message = json.dumps({"choices": [{"delta": {"content": PLAN}}]})
            usage = json.dumps(
                {"choices": [], "usage": {"prompt_tokens": 50, "completion_tokens": 25}}
            )
            return httpx.Response(
                200, text=f"data: {message}\n\ndata: {usage}\n\ndata: [DONE]\n\n"
            )

        with patch.dict(
            os.environ,
            AFTERCODE_AI_BASE_URL="https://example.invalid/v1",
            AFTERCODE_AI_KEY="fixture-token",
        ):
            p = HTTPProvider(config, httpx.MockTransport(handler))
            self.assertEqual(await p.models(), ["fixture"])
            stats = {}
            m = self.job().mission
            plan = await propose(
                config, m.tasks, list(m.index.records.values()), 10, stats, p
            )
        self.assertEqual(plan.tasks[0].id, "sherlock")
        self.assertEqual(stats["output_tokens"], 25)
        self.assertNotIn("fixture-token", json.dumps(stats))
