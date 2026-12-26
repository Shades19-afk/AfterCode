"""Integrity checks on the frozen evaluation package, independent of exact scores."""

import unittest

from .common import OUT, verify
from .score import collect, metrics, read


class Scoring(unittest.TestCase):
    def test_engine(self):
        verify()

    def test_pairs(self):
        rows = collect()
        for mode in ("automatic", "assisted"):
            subset = [r for r in rows if r["mode"] == mode]
            self.assertEqual(len(subset), 60)
            keys = {(r["app"], r["index"]) for r in subset}
            self.assertEqual(len(keys), 30)
            for key in keys:
                pair = [r for r in subset if (r["app"], r["index"]) == key]
                self.assertCountEqual([r["defective"] for r in pair], [False, True])
            summary = read("metrics.json")[mode]
            self.assertEqual(
                metrics(subset), {k: v for k, v in summary.items() if k != "by_app"}
            )
            self.assertEqual(
                summary["completed"] + summary["skipped"] + summary["inconclusive"], 60
            )
            self.assertEqual(summary["tp"] + summary["fn"], 30)
        misses = sum(r["defective"] and r["result"] != "confirmed" for r in rows)
        lines = (OUT / "misses.md").read_text(encoding="utf8").splitlines()
        self.assertEqual(
            sum(s.startswith(("| store ", "| tasks ", "| console ")) for s in lines),
            misses,
        )

    def test_abstention_is_not_detection(self):
        common = {
            "kind": "observe",
            "proposal": "t",
            "review": False,
            "ms": 100,
            "same_signal": None,
            "augmented": False,
        }
        rows = [
            {**common, "defective": bad, "result": label}
            for bad, label in [
                (True, "confirmed"),
                (True, "suspicious"),
                (True, "insufficient"),
                (True, "skipped"),
                (False, "confirmed"),
                (False, "verified"),
            ]
        ]
        info = metrics(rows)
        self.assertEqual(info["precision"], 0.5)
        self.assertEqual(info["recall"], 0.25)
        self.assertEqual(info["false_alarm_rate"], 0.5)
        self.assertEqual(info["fn"], 3)
        self.assertEqual(info["completed"], 4)
