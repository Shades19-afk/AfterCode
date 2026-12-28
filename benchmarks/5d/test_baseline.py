"""Read-only checks for the published 5D dataset and deterministic scoring."""

import json
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from baseline import baseline
from lock import HERE
from score import ORDER

RESULTS = HERE / "results"


def load(name):
    return json.loads((RESULTS / name).read_text(encoding="utf8"))


class BaselineTests(unittest.TestCase):
    def test_lock_and_pairing(self):
        baseline("verify")
        rows = load("oracle.json")
        self.assertEqual(len(rows), 80)
        self.assertEqual(len({(r["app"], r["case"]) for r in rows}), 40)
        self.assertTrue(all(r["assigned"] == r["observed"] for r in rows))
        self.assertTrue(
            all(
                v == 1
                for v in Counter(
                    (r["app"], r["case"], r["observed"]) for r in rows
                ).values()
            )
        )

    def test_recompute_in_temporary_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for path in [RESULTS / "oracle.json", *RESULTS.glob("[AB]-*-*-*.json")]:
                shutil.copyfile(path, folder / path.name)
            baseline("score", folder)
            self.assertEqual(
                json.loads((folder / "metrics.json").read_text(encoding="utf8")),
                load("metrics.json"),
            )
            self.assertEqual(
                json.loads((folder / "cases.json").read_text(encoding="utf8")),
                load("cases.json"),
            )

    def test_denominators_and_increment(self):
        results = load("metrics.json")
        for level in ["confirmed", "inclusive"]:
            for mode in "ABC":
                m = results[mode][level]
                self.assertEqual(m["tp"] + m["fn"], 40)
                self.assertEqual(
                    m["fp"]
                    + m["tn"]
                    + m["inconclusive_healthy"]
                    + m["skipped_healthy"],
                    40,
                )
                self.assertEqual(m["skipped"] + m["tested"] + m["inconclusive"], 80)
            union = set(results["A"][level]["detected"]) | set(
                results["B"][level]["detected"]
            )
            self.assertEqual(union, set(results["C"][level]["detected"]))
            increments = [
                k for name in ORDER for k in results["D"][name][level]["incremental"]
            ]
            self.assertCountEqual(union, increments)
