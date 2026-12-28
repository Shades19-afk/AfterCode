"""Offline verification of recorded measurements using disposable source fixtures."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from run import CASES, FILES, HERE, Observation, SourceOptions, digest, retrieve, setup
from score import KEY, score

from aftercode.intelligence.catalog import load
from aftercode.intelligence.reason import citation
from aftercode.intelligence.service import verify


class Replay(unittest.TestCase):
    def test_refuse_partial(self):
        with self.assertRaises(ValueError):
            score({"rows": {}})

    def test_abstention_is_a_miss(self):
        row = {
            "claims": [],
            "usage": {
                "calls": 1,
                "input_tokens": 1,
                "output_tokens": 1,
                "latency_ms": 0,
            },
            "hits": [],
            "ms": 0,
        }
        data = {
            "rows": {str(i + 1): dict.fromkeys("ABCDE", row) for i in range(len(KEY))}
        }
        result = score(data)
        self.assertEqual(result["A"]["top3"], [0, 25, 0])
        self.assertEqual(result["E"]["abstention"], [7, 7, 1])

    def test_fresh_indexes_and_scores(self):
        recorded = json.loads((HERE / "results.json").read_text(encoding="utf8"))
        self.assertEqual(recorded["meta"]["inputs"], digest([CASES, FILES]))
        self.assertEqual(
            score(recorded),
            json.loads((HERE / "metrics.json").read_text(encoding="utf8")),
        )
        self.assertEqual(len(KEY), len(CASES))
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ):
            indexes = setup(Path(tmp))
            for n, (repo, symptom, module, code, result) in enumerate(CASES, 1):
                project = indexes[repo]["project"]
                row = recorded["rows"][str(n)]
                target = KEY[n - 1]
                if target:
                    file = load(project)[0][target[0]]
                    self.assertIn(target[1], [c["symbol"] for c in file["chunks"]])
                observation = Observation(
                    id="e1",
                    run="synthetic",
                    at="2026-01-01T00:00:00Z",
                    project=project,
                    reference="/test",
                    module=module,
                    code=code,
                    condition=symptom,
                    result=result,
                    reliability="incomplete"
                    if result == "missing"
                    else "warning"
                    if module == "TESLA"
                    else "observed"
                    if result == "pass"
                    else "confirmed",
                )
                for arm in "CD":
                    hits = retrieve(
                        project,
                        [observation],
                        SourceOptions(project=project, query=symptom),
                        {},
                        lexical=arm == "C",
                    )
                    self.assertEqual(
                        [[h["path"], h["symbol"]] for h in hits],
                        row[arm]["hits"],
                        (arm, n),
                    )
                    verify(project, [citation(project, h) for h in hits])
                for _, path, name in row["E"]["claims"]:
                    if path is not None:
                        self.assertIn([path, name], row["D"]["hits"])
                if row["E"]["protected"]:
                    self.assertEqual(row["A"]["claims"], row["E"]["claims"])
