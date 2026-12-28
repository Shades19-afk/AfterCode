"""Offline validation. Proposals and their functional behavior cannot be reconstructed."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from study import HERE, digest, jobs, objective, prepare, setup, summary


class Study(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / "results.json").read_text(encoding="utf8"))

    def test_rebuild_prompts(self):
        with patch.dict(os.environ), tempfile.TemporaryDirectory() as tmp:
            projects = setup(Path(tmp).resolve())
            prompts = {
                key: digest(prepare(objective(i, projects, use)).prompt)
                for key, i, use in jobs()
            }
            self.assertEqual(prompts, self.data["meta"]["prompts"])

    def test_recorded_rates(self):
        with redirect_stdout(io.StringIO()):
            summary(self.data)
        rows = self.data["rows"]
        self.assertEqual(len(rows), 40)
        self.assertEqual(sum(len(r["attempts"]) for r in rows.values()), 43)
        self.assertEqual(
            [k for k, r in rows.items() if not r["retained"]], ["8+", "14+", "15+"]
        )
        self.assertEqual([k for k, r in rows.items() if r.get("extra")], ["31+"])

    def test_incomplete(self):
        self.data["rows"]["1+"]["attempts"] = []
        with self.assertRaises(ValueError):
            summary(self.data)

    def test_unmeasured(self):
        self.data["rows"]["1+"]["attempts"][0]["input_tokens"] = None
        with self.assertRaises(ValueError):
            summary(self.data)
