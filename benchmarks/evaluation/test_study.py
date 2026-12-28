"""No network, no model calls. Replay from inert snapshots and structured responses."""

import json
import unittest

from history import replay
from run_study import (
    CONFIG,
    HERE,
    Usage,
    digest,
    fingerprint,
    key_for,
    observations,
    validate_usage,
)
from score_study import grade, report, verify, wilson


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf8"))


class Evaluation(unittest.TestCase):
    def test_history(self):
        saved = read("history.json")
        for study in ("6B", "6C"):
            self.assertEqual(replay(study), saved[study])

    def test_reproducible(self):
        self.assertEqual(fingerprint(), read("freeze.json")["candidate"])
        self.assertEqual(
            digest((HERE / "answers.py").read_text(encoding="utf8")),
            "f429091b76f9e43964884e097357a19030f71972e7237f42a62ae06fbf5b31d7",
        )
        result = report(read("results.json"))
        self.assertEqual(result, read("report.json"))
        self.assertEqual(len(result["cases"]), 40)
        self.assertEqual(len(result["metrics"]), 7)
        for values in result["metrics"].values():
            self.assertEqual(values["top1"][1], 32)
            self.assertEqual(values["abstention"][1], 8)
            self.assertEqual(values["healthy_alarms"][1], 3)
            self.assertLessEqual(values["top1"][0], values["coverage"][0])

    def test_partial_or_missing_measurement(self):
        data = read("results.json")
        del data["rows"]["1"]
        with self.assertRaises(ValueError):
            verify(data)
        with self.assertRaises(ValueError):
            validate_usage(Usage(input_tokens=50, output_tokens=5))

    def test_cache_partitioning(self):
        rows = observations(("example", "A filter changed", "Nexus.filter"), 1)
        meta = {"settings": CONFIG.model_dump(), "model": "one"}
        hit = {
            "id": "c",
            "path": "src/x.ts",
            "symbol": "name",
            "start": 1,
            "evidence": "e1",
            "text": "function name(){}",
            "revision": "v1",
        }
        k = key_for(meta, rows, [hit])[0]
        self.assertEqual(k, key_for(meta, rows, [hit])[0])
        self.assertNotEqual(k, key_for({**meta, "model": "two"}, rows, [hit])[0])
        self.assertNotEqual(k, key_for(meta, rows, [{**hit, "revision": "v2"}])[0])
        self.assertNotEqual(k, key_for(meta, rows, [])[0])
        rows[0].project = 2
        self.assertNotEqual(k, key_for(meta, rows, [hit])[0])

    def test_correct_link_wrong_explanation(self):
        t = ("example.py", "present", "loading")
        hits = [["example.py", "present", 1, 3, "revision", "e1", []]]
        self.assertEqual(
            grade(1, t, ["async", ["e1"], *t[:2]], hits), (False, True, True)
        )
        self.assertEqual(
            grade(1, t, ["loading", ["e2"], *t[:2]], hits), (False, False, False)
        )
        self.assertEqual(
            grade(1, t, ["loading", ["e1"], *t[:2]], hits), (True, True, True)
        )
        self.assertEqual(wilson(0, 32)[0], 0)
