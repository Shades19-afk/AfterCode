"""Offline rescore and validation replay. Never connects to a provider."""

import json
import unittest
from time import monotonic

from run import (
    CASES,
    EMPTY,
    HERE,
    Ranking,
    Usage,
    candidates,
    digest,
    evaluate,
    graph,
    observations,
    score,
    verified,
)


class Replay(unittest.TestCase):
    def test_denominators(self):
        missing = {"claims": [], "usage": Usage().model_dump(), "pairs": []}
        values = score({"1": dict.fromkeys("ABCD", missing)})
        self.assertEqual(values["A"]["top1"], [0, 1, 0])
        self.assertEqual(values["A"]["top3"], [0, 1, 0])

    def test_recorded_results(self):
        saved = json.loads((HERE / "results.json").read_text(encoding="utf8"))
        rows = saved["rows"]
        self.assertEqual(saved["config"]["cases"], digest(CASES))
        self.assertEqual(len(rows), len(CASES))
        self.assertEqual(score(rows), saved["metrics"])
        for i in range(len(CASES)):
            case = rows[str(i + 1)]
            records = observations(i)
            edges = graph(records)
            local = candidates(records, edges)
            c = case["C"]
            proposed = (
                EMPTY if c["usage"]["fallback"] else Ranking(hypotheses=c["claims"])
            )
            for arm, model in [("A", EMPTY), ("D", proposed)]:
                usage = Usage()
                checked = verified(model, local, records, "fixture", 1, usage, 3)
                result = evaluate(records, edges, checked, usage, monotonic())
                for key in ("pairs", "claims"):
                    self.assertEqual(case[arm][key], result[key], (i + 1, arm))
            for arm in "BC":
                usage = case[arm]["usage"]
                self.assertEqual(usage["calls"], 1)
                self.assertGreater(usage["output_tokens"], 0)
                self.assertGreater(usage["input_tokens"], 0)
            self.assertEqual(
                case["C"]["usage"]["latency_ms"], case["D"]["usage"]["latency_ms"]
            )
