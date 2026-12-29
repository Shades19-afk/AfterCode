"""Real application routes, synthetic reports, isolated storage and mock HTTP only."""

import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from pydantic import ValidationError

from aftercode.api import app
from aftercode.atlas.contracts import InvestigationRequest
from aftercode.atlas.provider import Unavailable
from aftercode.audit import evidence, store
from aftercode.models import config as cfg
from aftercode.models import ledger, routes
from aftercode.models import operations as ai
from aftercode.models.provider import CACHE, Adapter, Transport, approved
from aftercode.watson.engine import investigate

GOOD = '{"hypotheses":[{"cause":"runtime","support":["1"]}]}'
ROOT = "/api/audits/models"
HEAD = {"X-Aftercode": "local"}


def reply(text=GOOD, usage=True):
    content = {"choices": [{"message": {"content": text}, "finish_reason": "stop"}]}
    if usage:
        content["usage"] = {"prompt_tokens": 10, "completion_tokens": 7}
    return httpx.Response(200, json=content)


def fixture():
    area = evidence.area("Orbit")
    evidence.finish(area)
    evidence.add(
        area, "runtime.version", "Private title", "Install", location="private.py"
    )
    return {
        "id": uuid4().hex,
        "scope": "test",
        "status": "complete",
        "started": "2026-01-01T00:00:00Z",
        "project": 7,
        "areas": [area],
    }


class Models(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(
            patch.dict(
                os.environ,
                AFTERCODE_DB=str(Path(tmp.name) / "test.db"),
                AFTERCODE_ARTIFACTS=str(Path(tmp.name) / "artifacts"),
            )
        )
        self.enterContext(patch.dict(cfg.SESSION, {}, clear=True))
        self.enterContext(patch.dict(routes.checks, {}, clear=True))
        self.enterContext(patch.dict(CACHE, {}, clear=True))
        self.p = cfg.Profile(
            provider="openai", model="synthetic", input_price=1, output_price=2
        )
        self.local = cfg.Profile(provider="ollama", model="test")
        self.key = uuid4().hex
        self.calls = []
        self.client = TestClient(app, headers=HEAD)
        self.addCleanup(self.client.close)
        self.enterContext(patch.object(cfg, "vault", return_value=None))

    def connect(self, p=None, **limits):
        p = p or self.p
        cfg.save(cfg.Settings(profiles=[p], default=p.id, local_only=False, **limits))
        cfg.connect(
            cfg.Credential(
                provider=p.provider,
                key=self.key,
                endpoint="https://example.invalid/v1"
                if p.provider == "compatible"
                else "",
            )
        )

    def adapter(self, *responses, p=None):
        seq = iter(responses)

        def respond(r):
            self.calls.append(r)
            response = next(seq)
            if isinstance(response, Exception):
                raise response
            return response

        return Adapter(p or self.p, "watson", transport=httpx.MockTransport(respond))

    async def test_default_no_keys_and_no_http(self):
        self.assertTrue(cfg.load().local_only)
        self.assertFalse(routes.choose("atlas")["active"])
        self.assertIsNone(ai.investigator(InvestigationRequest()))
        with patch.object(Transport, "fetch", side_effect=AssertionError):
            result = await investigate(fixture(), InvestigationRequest())
        self.assertTrue(result.hypotheses)
        self.assertEqual(ledger.dashboard()["rows"], [])

    def test_settings_profiles_routes_and_capabilities(self):
        vector = cfg.Profile(provider="ollama", model="vector", capability="embedding")
        cfg.save(
            cfg.Settings(
                profiles=[self.p, self.local, vector],
                default=self.p.id,
                overrides={
                    "atlas": self.local.id,
                    "embeddings": vector.id,
                    "code": "off",
                },
            )
        )
        self.assertEqual(cfg.load().choose("atlas"), self.local)
        self.assertEqual(cfg.load().choose("embeddings"), vector)
        for task in ("requirements", "reports", "watson", "code", "forge"):
            self.assertIsNone(cfg.load().choose(task))
        for override in (
            {"forge": self.p.id},
            {"reports": self.p.id},
            {"code": vector.id},
            {"embeddings": self.p.id},
            {"requirements": self.local.id},
        ):
            with self.assertRaises(ValidationError):
                cfg.Settings(profiles=[self.p, self.local, vector], overrides=override)
        for delta in (
            {"cache": True},
            {"capability": "embedding"},
            {"context": 1024, "output": 1024},
            {"model": "sk-bad"},
            {"retries": 2},
            {"input_price": -1},
            {"temperature": 1.1},
        ):
            with self.assertRaises(ValidationError):
                cfg.Profile.model_validate({**self.p.model_dump(), **delta})

    def test_local_only_and_external_approval(self):
        for enabled, approved_request in ((False, True), (True, False)):
            cfg.save(cfg.Settings(local_only=not enabled))
            with patch.object(Transport, "fetch", side_effect=AssertionError):
                res = self.client.post(
                    ROOT + "/test",
                    json={"provider": "openai", "external": approved_request},
                )
                self.assertEqual(res.status_code, 503)
        self.assertEqual(ledger.dashboard()["rows"], [])
        self.assertEqual(
            self.client.post(
                ROOT + "/settings",
                json={},
                headers={"Origin": "https://example.invalid"},
            ).status_code,
            403,
        )

    def test_credential_redaction_replacement_and_disconnect(self):
        self.connect()
        old = cfg.connections()["openai"]
        before = routes.choose("watson")
        another = uuid4().hex
        response = self.client.post(
            ROOT + "/connect", json={"provider": "openai", "key": another}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(old["account"], cfg.SESSION)
        self.assertEqual(cfg.secret(cfg.connections()["openai"]), another)
        self.assertNotEqual(routes.choose("watson")["handle"], before["handle"])
        with store.database() as c:
            dump = "\n".join(c.iterdump())
        for value in (another, self.key):
            self.assertNotIn(value, response.text + dump)
        self.assertEqual(
            self.client.post(
                ROOT + "/disconnect", json={"provider": "openai"}
            ).status_code,
            200,
        )
        self.assertFalse(cfg.SESSION)
        self.assertFalse(cfg.connections())
        self.assertEqual(cfg.load().default, "off")

    def test_missing_system_vault_session_fallback_and_expiry(self):
        r = self.client.post(
            ROOT + "/connect",
            json={"provider": "gemini", "key": self.key, "storage": "system"},
        )
        self.assertEqual(r.status_code, 409)
        self.assertNotIn(self.key, r.text)
        self.connect()
        cfg.SESSION.clear()
        self.assertFalse(routes.status()["providers"]["openai"]["configured"])
        with self.assertRaises(Unavailable):
            Transport("openai")

    def test_bad_urls_and_provider_errors_do_not_echo(self):
        for url in [
            "http://example.invalid",
            "https://user:pass@example.invalid/v1",
            "https://x.invalid?key=" + self.key,
            "https://x.invalid/" + self.key,
            "https://x.invalid/#secret",
            "https://x.invalid:90000",
            "https://x.invalid/../",
        ]:
            res = self.client.post(
                ROOT + "/connect",
                json={"provider": "compatible", "endpoint": url, "key": self.key},
            )
            self.assertEqual(res.status_code, 422)
            self.assertNotIn(self.key, res.text)
        self.assertEqual(
            cfg.validate_url("http://127.0.0.1:1000/v1/"), "http://127.0.0.1:1000/v1"
        )

    def test_stale_binding_source_scope_and_wrong_provider(self):
        self.connect()
        c = approved(self.p)
        c.model = routes.choose("watson")["handle"]
        with self.assertRaises(Unavailable):
            ai.bind(c, "code")
        with self.assertRaises(ValidationError):
            InvestigationRequest(
                mode="deep",
                inference=c,
                source={"project": 7, "share": True, "external": False},
            )
        with self.assertRaises(Unavailable):
            ai.bind(c.model_copy(update={"kind": "ollama"}), "watson")
        cfg.connect(cfg.Credential(provider="openai", key=uuid4().hex))
        with self.assertRaises(Unavailable):
            ai.bind(c, "watson")
        self.assertEqual(
            ai.investigator(
                InvestigationRequest(
                    strategy="ai", mode="deep", inference=approved(self.local)
                )
            ).contract,
            "code",
        )

    async def test_provider_payloads_and_authentication(self):
        for kind in ["openai", "gemini", "openrouter", "anthropic", "compatible"]:
            p = self.p.model_copy(update={"provider": kind})
            self.connect(p)
            claude = kind == "anthropic"
            r = (
                httpx.Response(
                    200,
                    json={
                        "stop_reason": "end_turn",
                        "content": [{"type": "text", "text": GOOD}],
                        "usage": {"input_tokens": 10, "output_tokens": 7},
                    },
                )
                if claude
                else reply()
            )
            client = self.adapter(r, p=p)
            self.assertEqual(await client.generate(approved(p), "JSON", {}), GOOD)
            request = self.calls[-1]
            self.assertTrue(
                request.url.path.endswith(
                    "/messages" if claude else "/chat/completions"
                )
            )
            self.assertEqual(
                request.headers["x-api-key" if claude else "Authorization"],
                self.key if claude else "Bearer " + self.key,
            )
            self.assertNotIn(self.key, request.content.decode() + str(request.url))
            self.assertEqual(
                json.loads(request.content)[
                    "max_completion_tokens" if kind == "openai" else "max_tokens"
                ],
                p.output,
            )
            self.assertEqual(client.attempts[0].input, 10)
            self.assertAlmostEqual(client.attempts[0].estimate, 24 / 1e6)
        report = ledger.dashboard()
        self.assertEqual(report["today"]["tokens"], 85)
        self.assertEqual(report["trend"][0]["successes"], 5)

    async def test_credential_rotation_blocks_queued_inference(self):
        self.connect()
        client = self.adapter(reply())
        self.connect()
        with self.assertRaises(Unavailable):
            await client.generate(approved(self.p), "JSON", {})
        self.assertFalse(self.calls)

    async def test_catalog_ignores_secret_and_rejects_redirects(self):
        self.connect()
        client = Transport(
            "openai",
            transport=httpx.MockTransport(
                lambda r: httpx.Response(
                    200, json={"data": [{"id": self.key}, {"id": "safe"}]}
                )
            ),
        )
        try:
            self.assertEqual([i["model"] for i in await client.catalog()], ["safe"])
        finally:
            await client.close()
        with self.assertRaises(Unavailable):
            await self.adapter(
                httpx.Response(307, headers={"location": "https://example.invalid"})
            ).generate(approved(self.p), "JSON", {})
        self.assertEqual(len(self.calls), 1)

    async def test_error_categories_and_private_diagnostics(self):
        self.connect()
        for response, category in [
            (httpx.Response(401, text=self.key), "Credential"),
            (httpx.Response(429), "rate limited"),
            (httpx.Response(413), "context"),
            (httpx.Response(404), "unavailable"),
            (httpx.Response(503), "service"),
            (httpx.Response(200, text="x"), "Malformed"),
            (reply(self.key), "content"),
            (reply("{}"), "structured"),
            (httpx.ReadTimeout(self.key), "timeout"),
            (httpx.ConnectError(self.key), "network"),
        ]:
            with self.assertRaisesRegex(Unavailable, category):
                await self.adapter(response).generate(approved(self.p), "JSON", {})
        dashboard = ledger.dashboard()
        self.assertNotIn(self.key, str(dashboard))
        self.assertEqual(dashboard["trend"][0]["failures"], 10)

    async def test_retry_limits_and_missing_usage(self):
        p = self.p.model_copy(update={"retries": 1})
        self.connect(p, requests=2)
        client = self.adapter(httpx.Response(429), reply(usage=False), p=p)
        await client.generate(approved(p), "JSON", {})
        self.assertEqual(len(client.attempts), 2)
        self.assertIsNone(client.attempts[-1].estimate)
        self.assertEqual(ledger.dashboard()["today"]["tokens"], p.context * 2)
        with self.assertRaises(Unavailable):
            await self.adapter(reply()).generate(approved(p), "JSON", {})
        self.assertEqual(len(self.calls), 2)

    async def test_reservations_cannot_race_or_overdraw(self):
        self.connect(tokens=self.p.context)
        pending = ledger.Attempt(self.p, "watson")
        with self.assertRaises(Unavailable):
            await self.adapter(reply()).generate(approved(self.p), "JSON", {})
        self.assertFalse(self.calls)
        pending.finish("cancelled")
        self.assertEqual(ledger.dashboard()["today"]["tokens"], self.p.context)

    async def test_concurrent_request_limit(self):
        self.connect(requests=1)
        results = await asyncio.gather(
            *(asyncio.to_thread(ledger.Attempt, self.p, "atlas") for _ in range(3)),
            return_exceptions=True,
        )
        self.assertEqual(sum(isinstance(r, Unavailable) for r in results), 2)

    async def test_cost_cap_requires_prices_even_after_unpriced_request(self):
        self.connect(usd=0.000001)
        with self.assertRaises(Unavailable):
            await self.adapter(reply()).generate(approved(self.p), "JSON", {})
        unpriced = self.p.model_copy(update={"input_price": None})
        with self.assertRaises(Unavailable):
            ledger.Attempt(unpriced, "watson")
        self.assertFalse(self.calls)
        cfg.save(cfg.Settings(local_only=False))
        a = ledger.Attempt(unpriced, "watson")
        a.finish("failed")
        cfg.save(cfg.Settings(local_only=False, usd=100))
        with self.assertRaises(Unavailable):
            ledger.Attempt(self.p, "watson")

    async def test_local_size_capability_cpu_and_cache(self):
        p = self.local.model_copy(update={"device": "cpu", "cache": True})
        tags = httpx.Response(200, json={"models": [{"name": "test", "size": 1024}]})
        meta = httpx.Response(200, json={"capabilities": ["completion"]})
        chat = httpx.Response(
            200,
            json={
                "done": True,
                "message": {"content": GOOD},
                "prompt_eval_count": 12,
                "eval_count": 7,
            },
        )
        for issue in (
            {"remote_model": "remote"},
            {"capabilities": ["embedding"]},
            {"capabilities": ["completion"], "model_info": {"x.context_length": 10}},
        ):
            with self.assertRaises(Unavailable):
                await self.adapter(tags, httpx.Response(200, json=issue), p=p).generate(
                    approved(p), "JSON", {}
                )
        await self.adapter(tags, meta, chat, p=p).generate(approved(p), "JSON", {})
        self.assertEqual(json.loads(self.calls[-1].content)["options"]["num_gpu"], 0)
        hit = self.adapter(p=p)
        await hit.generate(approved(p), "JSON", {})
        self.assertTrue(hit.cached)
        self.assertEqual(ledger.dashboard()["trend"][0]["cached"], 1)

    async def test_comparison_authority_evidence_support_and_no_accuracy(self):
        report = fixture()
        inv = await investigate(report, InvestigationRequest())
        report["investigations"] = [inv.model_dump()]
        store.save(report)
        self.assertEqual(ai.sources()[0]["investigation"], inv.id)
        self.connect()
        other = self.p.model_copy(update={"provider": "gemini"})
        self.connect(other)
        profiles = [self.p, other]
        cfg.save(cfg.Settings(local_only=False, profiles=profiles))
        request = ai.Compare(
            audit=report["id"],
            investigation=inv.id,
            approved=True,
            external=True,
            profiles=[p.id for p in profiles],
            review=ai.signature(profiles),
        )

        async def mocked(client, path, body):
            text = body["messages"][0]["content"]
            self.assertNotIn("private.py", text)
            self.assertNotIn("Private title", text)
            return reply(
                GOOD if client.kind == "openai" else GOOD.replace('"1"', '"invalid"')
            ).json()

        with patch.object(Transport, "fetch", mocked):
            with self.assertRaises(Unavailable):
                await ai.compare(request)
            request.multiple = True
            with self.assertRaises(Unavailable):
                await ai.compare(
                    request.model_copy(update={"investigation": uuid4().hex})
                )
            a, b = await ai.compare(request)
        self.assertTrue(a["valid"])
        self.assertEqual(a["supported"], 1)
        self.assertTrue(b["structured"])
        self.assertFalse(b["valid"])
        self.assertIsNone(a["accuracy"])
        self.assertEqual(len(ledger.dashboard()["rows"]), 2)

    async def test_real_route_failure_preserves_deterministic_evidence(self):
        self.connect()
        report = fixture()
        store.save(report)
        c = approved(self.p)
        c.model = routes.choose("watson")["handle"]
        with patch.object(Transport, "fetch", return_value={"choices": []}):
            r = self.client.post(
                "/api/audits/" + report["id"] + "/investigations",
                json={"mode": "standard", "inference": c.model_dump()},
            )
        self.assertEqual(r.status_code, 200)
        result = r.json()
        self.assertTrue(result["usage"]["fallback"])
        self.assertEqual(result["usage"]["model"], self.p.model)
        self.assertEqual(result["hypotheses"][0]["cause"], "runtime")
        self.assertNotIn(self.key, r.text)

    async def test_embedding_approval_and_structural_fallback(self):
        from unittest.mock import Mock

        from aftercode.intelligence.search import Search

        p = cfg.Profile(provider="ollama", model="vectors", capability="embedding")
        cfg.save(cfg.Settings(profiles=[p], overrides={"embeddings": p.id}))
        s = Search(query="total", embedding=routes.choose("embeddings")["handle"])
        with self.assertRaises(ValueError):
            await ai.rerank(7, s)
        s.share_embeddings = True
        index = Mock(nodes={"item": {}}, rank=Mock(return_value=[{"id": "item"}]))
        index.graph.return_value = {}
        candidates = [{"id": "item", "text": "a" * 500}]
        with (
            patch.object(ai, "prepare", return_value=(index, [], candidates, False)),
            patch.object(Transport, "local_check"),
            patch.object(Transport, "fetch") as fetch,
        ):
            fetch.return_value = {
                "embeddings": [[1, 0], [1, 0]],
                "prompt_eval_count": 7,
            }
            self.assertEqual((await ai.rerank(7, s))["semantic"], "local reranking")
            self.assertEqual(len(fetch.call_args.args[1]["input"][1]), 420)
            fetch.return_value = {"embeddings": [[], []]}
            self.assertIn("fallback", (await ai.rerank(7, s))["semantic"])
        self.assertEqual(ledger.dashboard()["rows"][1]["input_tokens"], 7)

    def test_forge_profile_can_only_route_to_approved_local_model(self):
        cfg.save(
            cfg.Settings(profiles=[self.local], overrides={"forge": self.local.id})
        )
        job = {
            "objective": {
                "project": 7,
                "category": "calculation",
                "observed": "wrong value",
                "expected": "right value",
                "regression": "check totals after adding",
            },
            "approval": "a" * 64,
            "prepare": True,
            "share": True,
            "selection": routes.choose("forge")["handle"],
        }
        with patch("aftercode.forge.routes.generate", return_value={}) as generate:
            path = "/api/audits/forge/generate"
            self.assertEqual(self.client.post(path, json=job).status_code, 200)
            self.assertEqual(generate.call_args.kwargs["provider"].profile, self.local)
            for change in [
                {"selection": "wrong"},
                {"share": False},
                {"prepare": False},
            ]:
                self.assertEqual(
                    self.client.post(path, json={**job, **change}).status_code, 422
                )
            self.assertEqual(generate.call_count, 1)

    async def test_comparison_rejects_unapproved_or_changed_selection(self):
        self.connect()
        profiles = [self.p, self.local]
        cfg.save(cfg.Settings(local_only=False, profiles=profiles))
        spec = ai.Compare(
            audit=uuid4().hex,
            investigation=uuid4().hex,
            profiles=[p.id for p in profiles],
            approved=False,
            review=ai.signature(profiles),
        )
        for delta in (
            {},
            {"approved": True},
            {"approved": True, "external": True, "review": "stale"},
        ):
            with self.assertRaises(Unavailable):
                await ai.compare(spec.model_copy(update=delta))
        self.assertEqual(ledger.dashboard()["rows"], [])

    async def test_cancellation_releases_slot_records_failure(self):
        self.connect()
        started = asyncio.Event()

        async def wait(request):
            started.set()
            await asyncio.sleep(30)

        adapter = Adapter(self.p, "watson", transport=httpx.MockTransport(wait))
        inv = await investigate(fixture(), InvestigationRequest())
        work = asyncio.create_task(ai.evaluate(inv, adapter))
        await asyncio.wait_for(started.wait(), 5)
        work.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await work
        self.assertEqual(ledger.dashboard()["rows"][0]["status"], "cancelled")
        async with asyncio.timeout(2), ai.lane():
            self.assertFalse(ai.EXTRA)
