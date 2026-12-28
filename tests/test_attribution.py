import asyncio
import json
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from aftercode.atlas.contracts import InvestigationRequest
from aftercode.intelligence.contracts import Pick, Picks
from aftercode.intelligence.ranking import rerank
from aftercode.watson.attribution import review, route
from aftercode.watson.engine import verified
from aftercode.watson.investigation import investigate_local
from aftercode.watson.models import Observation, Ranking, Usage
from aftercode.watson.reasoning import candidates, graph


class Attribution(unittest.TestCase):
    def setUp(self):
        self.row = Observation(
            project=5,
            id="a",
            module="Nexus",
            code="update",
            condition="busy spinner stays visible",
            reliability="confirmed",
            reference="/x",
            run="r",
            at="now",
            component="badge",
        )
        self.hit = {
            "id": "id",
            "path": "cart.ts",
            "symbol": "charge",
            "start": 1,
            "end": 2,
            "revision": "r1",
            "score": 2,
            "reasons": ["exact symbol"],
            "text": "async function charge(){ setBusy(true) }",
            "evidence": "a",
        }

    def checked(self, records):
        return verified(
            Ranking(hypotheses=[]),
            candidates(records, graph(records)),
            records,
            "r",
            5,
            Usage(),
            3,
        )

    def assess(self, *causes, others=()):
        rows = [self.row, *others]
        return review(
            "adaptive",
            rows,
            self.checked(rows),
            Picks(leads=[Pick(cause=c, evidence=1, source=1) for c in causes]),
            [self.hit],
            "",
            [],
        )

    def routing(self, *others, budget=60):
        rows = [self.row, *others]
        return route("adaptive", rows, self.checked(rows), [self.hit], budget, True)[0]

    def test_wrong_mechanism_despite_valid_location(self):
        d = self.assess("async")
        self.assertIsNotNone(d.claims[-1].source)
        self.assertEqual(d.claims[-1].support, "Unsupported")
        self.assertFalse(d.ranking)

    def test_partial_acceptance_over_generic_rule(self):
        d = self.assess("async", "loading")
        self.assertEqual(d.handoff.candidate, "loading")
        self.assertEqual(d.handoff.ranges[0].revision, "r1")
        self.assertFalse(d.handoff.eligible)
        self.assertTrue(d.handoff.withheld)
        self.assertEqual(d.claims[-2].support, "Unsupported")
        self.assertIn("binding", d.claims[-1].alternatives)
        self.assertNotIn("setBusy", d.model_dump_json())

    def test_isolate_unrelated_evidence(self):
        self.hit["evidence"] = "b"
        self.assertFalse(self.assess("loading").ranking)
        self.assertFalse(self.routed_without_source())

    def routed_without_source(self):
        return route("adaptive", [self.row], [], [], 40, True)[0]

    def test_comment_is_not_behavior(self):
        self.hit["text"] = "function charge(){ /* setBusy(true) */ }"
        self.assertFalse(self.assess("loading").ranking)

    def test_counterexample(self):
        other = self.row.model_copy(update={"result": "pass", "id": "b"})
        d = self.assess("loading", others=[other])
        self.assertFalse(self.routing(other))
        self.assertFalse(d.ranking)
        self.assertEqual(d.claims[-1].support, "Contradicted")
        self.assertTrue(d.handoff.contradictions)

    def test_specific_signal_survives_disagreement(self):
        self.row.code = "subtotal"
        self.assertFalse(self.routing())
        self.assertEqual(self.assess("loading").handoff.candidate, "calculation")

    def test_budget(self):
        self.assertTrue(self.routing())
        self.assertFalse(self.routing(budget=0))
        self.row.reliability = "incomplete"
        self.assertFalse(self.routing())
        self.assertTrue(self.assess("loading").handoff.verification)

    def test_conflicting_independent_candidates(self):
        self.hit["text"] = "function charge(){setBusy(true);return price*2}"
        self.row.condition = "busy spinner and wrong total"
        d = self.assess("loading", "calculation")
        self.assertFalse(d.ranking)
        self.assertTrue(all(c.alternatives for c in d.claims[-2:]))

    def test_multiple_failures(self):
        second = self.row.model_copy(
            update={"module": "Orbit", "code": "deps.conflict", "id": "b"}
        )
        self.assertTrue(self.routing(second))
        d = self.assess("loading", others=[second])
        self.assertEqual(
            [d.claims[i].cause for i in d.ranking], ["dependencies", "loading"]
        )
        self.assertFalse(d.handoff.eligible)

    def test_wrong_run(self):
        with self.assertRaises(ValueError):
            self.assess(
                "loading",
                others=[self.row.model_copy(update={"id": "b", "run": "other"})],
            )

    def test_opt_in(self):
        for kwargs in [
            {"strategy": "ai"},
            {"strategy": "structural"},
            {"strategy": "adaptive", "second_opinion": True},
            {
                "strategy": "validated",
                "mode": "deep",
                "inference": {
                    "model": "x",
                    "kind": "compatible",
                    "external": True,
                    "share": True,
                },
            },
        ]:
            with self.assertRaises(ValidationError):
                InvestigationRequest(**kwargs)

    def paired(self, change=False):
        client = BlindProvider()
        usage = Usage()
        options = InvestigationRequest(
            mode="deep",
            strategy="adaptive",
            source={"project": 5, "share": True},
            inference={"model": "fixture", "share": True},
            second_opinion=True,
        )
        rows = [self.row]
        fake = {
            "adaptive": [
                self.hit,
                {
                    **self.hit,
                    "symbol": "other",
                    "id": "two",
                    "text": "function other(){}",
                },
            ]
        }
        calls = [None, ValueError("stale")] if change else None
        with (
            patch("aftercode.watson.investigation.rankings", return_value=fake),
            patch("aftercode.watson.investigation.verify", side_effect=calls),
        ):
            d, ctx = asyncio.run(
                investigate_local(
                    options, "r", 5, rows, self.checked(rows), {}, usage, client
                )
            )
        return client, d, ctx, usage

    def test_blind_read_has_no_prior_answer(self):
        provider, d, ctx, usage = self.paired()
        self.assertEqual(usage.calls, 2)
        self.assertEqual(len(provider.prompts), 2)
        original, blind = provider.prompts
        self.assertLess(original.index("charge"), original.index("other"))
        self.assertGreater(blind.index("charge"), blind.index("other"))
        self.assertNotIn('"cause":"loading"', blind)
        self.assertEqual(d.confidence, "Likely diagnosis")
        self.assertEqual(len(ctx.leads), 1)
        self.assertFalse(d.handoff.eligible)

    def test_revision_change_withholds_handoff(self):
        _, d, ctx, usage = self.paired(change=True)
        self.assertIn("stale", usage.fallback)
        self.assertFalse(ctx.leads)
        self.assertFalse(d.handoff.ranges)
        self.assertIsNone(d.handoff.candidate)

    def test_fusion_and_unique_symbols(self):
        other = {**self.hit, "id": "b", "reasons": ["lexical BM25"]}
        for mode in ("structural", "fusion", "adaptive", "exact"):
            hits = rerank([other, self.hit], [self.hit, other], mode, 3)
            self.assertEqual(hits[0]["id"], "id")
            self.assertEqual(len({h["id"] for h in hits}), len(hits))


class BlindProvider:
    def __init__(self):
        self.prompts = []

    async def generate(self, config, prompt, progress):
        self.prompts.append(prompt)
        progress.update(input_tokens=101, output_tokens=22, calls=1)
        proposals = [{"cause": "loading", "evidence": 1, "source": len(self.prompts)}]
        if len(self.prompts) == 1:
            proposals.append({"cause": "filter", "evidence": 1, "source": 2})
        return json.dumps({"leads": proposals})

    async def close(self):
        pass
