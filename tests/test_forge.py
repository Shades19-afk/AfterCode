"""Read-only FORGE regression cases, all using inert, disposable project files."""

import asyncio
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from aftercode.api import app, db
from aftercode.atlas.registry import registry
from aftercode.audit import store
from aftercode.forge import library
from aftercode.forge.context import prepare, preview
from aftercode.forge.engine import generate
from aftercode.forge.integrity import Refusal, validate
from aftercode.forge.models import Attempt, Generate, Objective, Replacement
from aftercode.intelligence.catalog import build, load

GOOD = '{"before":"n + rate","after":"n * rate"}'
BASE = "/api/audits/forge"
HEAD = {"X-Aftercode": "local"}


class Writer:
    def __init__(self, *responses):
        self.responses = iter(responses or [GOOD])
        self.requests = []

    async def generate(self, config, prompt, progress):
        self.requests.append(prompt)
        progress.update(calls=1, input_tokens=166, output_tokens=20)
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        if callable(response):
            return response()
        return response


class Forge(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "wood"
        self.root.mkdir()
        self.file = self.root / "price.py"
        self.original = b"\xef\xbb\xbfdef bill(n, rate):\r\n    return n + rate"
        self.file.write_bytes(self.original)
        (self.root / "test_price.py").write_text(
            "def test_bill():\n    assert bill(2,4) == 8\n"
        )
        (self.root / ".env").write_text("disabled")
        (self.root / "other.py").write_text("unrelated = 1")
        env = patch.dict(os.environ, AFTERCODE_DB=str(self.base / "state.db"))
        env.start()
        self.addCleanup(env.stop)
        with closing(db()) as c, c:
            c.execute("INSERT INTO projects(path) VALUES(?)", (str(self.root),))
        build(1, {})
        self.q = Objective(
            project=1,
            category="calculation",
            path="price.py",
            symbol="bill",
            observed="A second board adds one to the bill",
            expected="Bill each board at the listed rate",
            regression="Check empty orders cost zero",
        )

    def job(self, **settings):
        return Generate(
            objective=self.q,
            approval=prepare(self.q).plan.approval,
            share=True,
            prepare=True,
            **settings,
        )

    def one(self, *responses):
        return asyncio.run(generate(self.job(), Writer(*responses))).candidates[0]

    def test_registration_and_consent(self):
        self.assertIn("forge", registry.agents)
        self.assertNotIn("forge", registry.modules.values())
        for params in (
            {"share": False},
            {"prepare": False},
            {"retries": 2},
            {"alternatives": 3},
            {"execute": True},
        ):
            with self.assertRaises(ValueError):
                Generate.model_validate({**self.job().model_dump(), **params})

    def test_eligibility(self):
        for change, status in [
            ({"observed": ""}, "Requires developer clarification"),
            ({"regression": "check"}, "Requires additional evidence"),
            ({"path": "missing.py"}, "Stale investigation"),
            ({"expected": "token=example"}, "Unsupported repair"),
            ({"run": "lost", "investigation": "lost"}, "Stale investigation"),
        ]:
            self.assertEqual(
                preview(self.q.model_copy(update=change)).eligibility, status
            )

    def test_protected_paths(self):
        for path in (
            "../price.py",
            "C:/price.py",
            "/price.py",
            "price.py:extra",
            "test_price.py",
            "specs/price.ts",
            "scripts/price.py",
            "package.json",
            ".env",
            "dist/price.ts",
            "node_modules/a.js",
            "auth.py",
            "settings.py",
        ):
            self.assertFalse(
                preview(self.q.model_copy(update={"path": path})).approval, path
            )

    def test_edit_and_copy(self):
        w = Writer()
        p = asyncio.run(generate(self.job(), w)).candidates[0]
        self.assertEqual(p.state, "Awaiting verification")
        self.assertFalse(p.handoff.verified or p.handoff.execution_allowed)
        self.assertEqual(p.handoff.tests, ["test_price.py"])
        self.assertNotIn("assert bill", w.requests[0])
        self.assertNotIn("n * rate", p.model_dump_json())
        work = library.directory(p.id) / "work"
        self.assertEqual(
            {x.name for x in work.iterdir()}, {"price.py", "test_price.py"}
        )
        self.assertEqual(
            (work / "price.py").read_bytes(), self.original.replace(b"+", b"*")
        )
        self.assertEqual(self.file.read_bytes(), self.original)
        v = library.view(p.id)
        self.assertIn("No newline at end of file", v.diff)
        self.assertFalse(v.stale)
        self.file.write_bytes(self.original + b"\r\n")
        self.assertTrue(library.view(p.id).stale)

    def test_preflight(self):
        job = self.job()
        w = Writer()
        job.objective.expected = "Change to a different rule"
        with self.assertRaises(Refusal):
            asyncio.run(generate(job, w))
        self.assertFalse(w.requests)

    def test_test_changes_block_generation(self):
        job = self.job()
        w = Writer()
        (self.root / "test_price.py").write_text("changed = True")
        with self.assertRaises(Refusal):
            asyncio.run(generate(job, w))
        self.assertFalse(w.requests)

    def test_midflight_edit(self):
        def change():
            self.file.write_bytes(self.original + b"\n")
            return GOOD

        p = self.one(change)
        self.assertFalse(p.available)
        self.assertEqual(p.state, "Rejected")
        self.assertFalse(list(self.base.glob(".aftercode-forge-*/*")))
        self.assertEqual(self.file.read_bytes(), self.original + b"\n")

    def test_stale_index(self):
        self.file.write_bytes(self.original + b"\r\n")
        self.assertEqual(preview(self.q).eligibility, "Stale investigation")

    def test_bounded_regeneration(self):
        p = self.one("bad", GOOD)
        self.assertEqual(p.regenerations, 1)
        self.assertFalse(p.attempts[0].structured)
        self.assertTrue(p.available)
        self.assertEqual(sum(a.input_tokens for a in p.attempts), 332)
        p = self.one(
            '{"before":"x","after":"foo","file":"path"}',
            '{"before":"a","before":"n + rate","after":"n * rate"}',
        )
        self.assertEqual(p.state, "Rejected")

    def test_provider_failure(self):
        p = self.one(RuntimeError("sensitive diagnostics"))
        self.assertEqual(p.attempts[0].provider_failures, 1)
        self.assertEqual(p.regenerations, 0)
        self.assertNotIn("sensitive", p.model_dump_json())
        self.assertFalse(p.available)

    def test_two_alternatives(self):
        a, b = asyncio.run(
            generate(
                self.job(alternatives=2),
                Writer(GOOD, GOOD, GOOD.replace("n * rate", "rate * n")),
            )
        ).candidates
        self.assertTrue(a.available and b.available)
        self.assertNotEqual(a.id, b.id)
        self.assertEqual(b.regenerations, 1)
        self.assertNotEqual(library.view(a.id).diff, library.view(b.id).diff)

    def test_integrity(self):
        target = prepare(self.q).plan.target
        for before, after in [
            ("n + rate", "n + rate"),
            ("rate", "fee"),
            ("n + rate", "777"),
            ("n + rate", "n *"),
            ("n + rate", "n * rate # noqa"),
            ("n + rate", "eval(n)"),
            ("n + rate", "n * rate\nassert True"),
            ("n + rate", "n * rate\nother=4"),
            ("n + rate", "n * rate\n    pass"),
            ("n + rate", "n * rate\x00"),
        ]:
            with self.subTest(after=after), self.assertRaises(Refusal):
                validate(
                    self.original,
                    target,
                    Replacement(before=before, after=after),
                    Attempt(),
                )

    def test_weaken_checks(self):
        self.file.write_text(
            "def bill(n, rate):\n    assert n > 0\n    return n + rate"
        )
        build(1, {})
        self.assertFalse(preview(self.q).approval)

    def test_unknown_workspace_entries_block_review(self):
        p = self.one()
        extra = library.directory(p.id) / "work" / "unexpected.py"
        extra.write_bytes(b"")
        with self.assertRaises(Refusal):
            library.view(p.id)
        self.assertTrue(extra.is_file())

    def test_tamper_and_delete(self):
        p = self.one()
        root = library.directory(p.id)
        (root / "work" / "test_price.py").write_text("pass")
        with self.assertRaises(Refusal):
            library.view(p.id)
        library.update(p.id)
        self.assertFalse(root.exists())
        self.assertFalse(library.history(1)[0].available)
        self.assertEqual(self.file.read_bytes(), self.original)

    def test_cleanup_does_not_follow_links(self):
        p = self.one()
        root = library.directory(p.id)
        external = self.base / "unrelated"
        external.write_text("preserve")
        (root / "work" / "price.py").unlink()
        os.link(external, root / "work" / "price.py")
        with self.assertRaises(Refusal):
            library.view(p.id)
        library.update(p.id)
        self.assertEqual(external.read_text(), "preserve")

    def test_css(self):
        self.q = self.q.model_copy(
            update={"path": "card.css", "symbol": ".card", "category": "layout"}
        )
        (self.root / "card.css").write_text(".card { width: 610px; }")
        self.assertTrue(self.one('{"before":"610px","after":"100%"}').available)
        hide = '{"before":"width: 610px","after":"display: none"}'
        self.assertFalse(self.one(hide, hide).available)

    def test_inline_sibling(self):
        self.q = self.q.model_copy(update={"path": "bill.ts"})
        (self.root / "bill.ts").write_text(
            "function bill(n:number,rate:number){return n + rate;}"
        )
        build(1, {})
        edit = '{"before":"n + rate;}","after":"n * rate;} other();"}'
        self.assertFalse(self.one(edit, edit).available)

    def test_api_lifecycle(self):
        with TestClient(app, headers=HEAD) as client:
            plan = client.post(BASE + "/plan", json=self.q.model_dump()).json()
            self.assertEqual(plan["eligibility"], "Eligible for proposal")
            self.assertEqual(client.post(BASE + "/generate", json={}).status_code, 422)
            with patch("aftercode.forge.routes.Adapter.generate", return_value=GOOD):
                r = client.post(BASE + "/generate", json=self.job().model_dump())
            self.assertEqual(r.status_code, 200)
            key = r.json()["candidates"][0]["id"]
            path = BASE + "/candidate/" + key
            self.assertIn("n * rate", client.post(path + "/export").text)
            self.assertEqual(
                client.post(path + "/reject", json={"reason": "Too risky"}).status_code,
                200,
            )
            self.assertEqual(client.post(path + "/export").status_code, 409)
            self.assertFalse(client.delete(path).json()["available"])
            self.assertEqual(
                client.get(BASE + "/1/library").json()["history"][0]["reason"],
                "Too risky",
            )

    def saved(self):
        f = load(1)[0]["price.py"]
        chunk = f["chunks"][0]
        ref = {
            "project": 1,
            "path": "price.py",
            "revision": f["revision"],
            "evidence": "v1",
            "symbol": "bill",
            "start": 1,
            "end": 2,
            "id": chunk["id"],
            "reasons": [],
            "score": 1.0,
        }
        self.q = self.q.model_copy(update={"run": "run1", "investigation": "inv1"})
        scope = {"project": 1, "run": "run1"}
        claim = {
            "category": "source",
            "retained": True,
            "cause": "calculation",
            "evidence": ["v1"],
            "source": ref,
            "observation": "failure",
            "confidence": "Likely diagnosis",
            "support": "Supported inference",
            "reason": "Scoped",
            "verify": "Compare",
        }
        handoff = dict(
            **scope,
            candidate="calculation",
            evidence=["v1"],
            confirmed=["v1"],
            ranges=[ref],
            contradictions=[],
            verification="Compare",
            withheld=[
                "Independent causal verification is absent. Automatic repair is disabled."
            ],
        )
        record = dict(
            **scope,
            id="v1",
            at="now",
            reference="check",
            module="SCOUT",
            code="assert_text",
            condition="Mismatch",
            reliability="confirmed",
        )
        inv = dict(
            **scope,
            id="inv1",
            at="now",
            mode="standard",
            findings=[],
            records=[record],
            links=[],
            unrelated=[],
            hypotheses=[],
            confidence="Plausible",
            next_step="Verify",
            gaps=[],
            usage={},
            duration_ms=1,
            source={"matches": [ref]},
            decision={
                "strategy": "adaptive",
                "routing": [],
                "claims": [claim],
                "ranking": [0],
                "confidence": claim["confidence"],
                "handoff": handoff,
            },
        )
        return {
            "project": 1,
            "id": "run1",
            "status": "completed",
            "scope": "test",
            "started": "now",
            "investigations": [inv],
        }

    def test_current_atlas_status(self):
        report = self.saved()
        report["status"] = "complete"
        store.save(report)
        self.assertEqual(preview(self.q).evidence, ["v1"])
        report["status"] = "partial"
        store.save(report)
        self.assertEqual(preview(self.q).eligibility, "Requires additional evidence")

    def test_watson(self):
        report = self.saved()
        store.save(report)
        plan = preview(self.q)
        self.assertEqual(plan.evidence, ["v1"], plan.reason)
        self.assertEqual(plan.automatic, "Ineligible for automatic repair")
        self.assertTrue(self.one().available)
        self.file.write_bytes(self.original + b"\n")
        self.assertEqual(preview(self.q).eligibility, "Stale investigation")

    def test_reject_unconfirmed_or_conflicting_evidence(self):
        for field in (
            "warning",
            "contradiction",
            "multiple",
            "unretained",
            "scope",
            "redirect",
            "feedback",
        ):
            report = self.saved()
            inv = report["investigations"][0]
            d = inv["decision"]
            if field == "warning":
                inv["records"][0]["reliability"] = "warning"
            elif field == "contradiction":
                d["handoff"]["contradictions"] = ["v2"]
            elif field == "multiple":
                d["handoff"]["withheld"].append("Multiple causes need isolation.")
            elif field == "unretained":
                d["claims"][0]["retained"] = False
            elif field == "scope":
                inv["records"][0]["project"] = 2
            elif field == "redirect":
                d["handoff"]["ranges"][0]["id"] = "other"
            else:
                inv["feedback"] = "incorrect"
            store.save(report)
            self.assertFalse(preview(self.q).approval, field)
