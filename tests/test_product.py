"""Milestone 12. Only synthetic reports and packaged fixtures."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from aftercode.api import app
from aftercode.audit import store
from aftercode.product.dashboard import overview
from aftercode.product.doctor import available
from aftercode.product.mcp import call

BASE = "/api/audits/workspace"


class Product(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = root / "data.db"
        self.enterContext(patch.dict(os.environ, AFTERCODE_DB=str(self.path)))
        self.client = self.enterContext(TestClient(app))

    def test_local_sample_variants(self):
        for variant, code in [("broken", 503), ("fixed", 200)]:
            path = BASE + "/sample/" + variant + "/"
            page = self.client.get(path)
            self.assertEqual(page.status_code, 200)
            self.assertIn("const fixed=" + str(code == 200).lower(), page.text)
            self.assertEqual(self.client.get(path + "inventory").status_code, code)
            self.assertIn("form-action 'none'", page.headers["content-security-policy"])
        self.assertEqual(self.client.get(BASE + "/sample/other/").status_code, 422)

    def test_doctor_privacy(self):
        with patch("aftercode.product.doctor.browser", return_value=False):
            r = self.client.get(BASE + "/doctor")
        self.assertEqual(r.status_code, 200)
        states = {i["name"]: i["state"] for i in r.json()}
        self.assertEqual(states["Browser"], "missing")
        self.assertEqual(states["External models"], "disabled")
        self.assertNotIn(str(self.path), r.text)

    def test_preview_lifetime(self):
        run = Mock()
        run.child.preview = b"jpeg"
        run.child.r.id = "browser"
        run.child.r.frame = 3
        path = "/api/audits/run/frame/browser"
        with patch.dict("aftercode.audit.routes.running", run=run):
            response = self.client.get(path)
            self.assertEqual(response.content, b"jpeg")
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(
                response.headers["cross-origin-resource-policy"], "same-origin"
            )
            run.child.r.id = "next"
            self.assertEqual(self.client.get(path).status_code, 204)
            run.child = None
            self.assertEqual(self.client.get(path).status_code, 204)
        self.assertEqual(self.client.get(path).status_code, 204)

    def test_busy_port(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen()
            self.assertFalse(available(s.getsockname()[1]))

    def test_doctor_no_database(self):
        cli = subprocess.run(
            [sys.executable, "-m", "aftercode.product", "doctor", "--json"],
            check=True,
            capture_output=True,
        )
        self.assertIn("Dashboard", [row["name"] for row in json.loads(cli.stdout)])
        self.assertFalse(self.path.exists())

    def test_empty_and_interrupted(self):
        self.assertEqual(self.client.get(BASE + "/overview").json(), [])
        store.save(
            {
                "id": "run",
                "scope": "alpha",
                "project": 7,
                "status": "running",
                "started": "now",
                "areas": [
                    {"status": "running", "findings": []},
                    {
                        "status": "tested",
                        "findings": [
                            {"level": "warning", "detail": "private example"},
                            {"level": "confirmed"},
                        ],
                    },
                ],
                "mission": {"tasks": [{"state": "approval"}]},
            }
        )
        self.assertEqual(overview({"run"})[0]["pending"], 1)
        row = self.client.get(BASE + "/overview").json()[0]
        self.assertEqual(
            (row["status"], row["tested"], row["total"], row["pending"]),
            ("interrupted", 1, 2, 0),
        )
        self.assertEqual((row["project"], row["confirmed"], row["warnings"]), (7, 1, 1))
        self.assertNotIn("private example", str(row))
        self.assertEqual(store.read("run", {"run"})["status"], "running")

    def test_no_tools_accept_user_paths(self):
        for tool in call("tools/list", {})["tools"]:
            with self.assertRaises(ValueError):
                call("tools/call", {"name": tool["name"], "arguments": {"path": "."}})
        with self.assertRaises(LookupError):
            call("tools/write", {})

    def test_stdio_handshake(self):
        requests = [
            {"jsonrpc": "2.0", "method": method, "id": i, "params": params}
            for i, (method, params) in enumerate(
                [
                    ("initialize", {"protocolVersion": "2025-06-18"}),
                    ("tools/list", {}),
                    ("tools/call", {"name": "inspect_sample"}),
                    ("tools/call", {"name": "apply_patch"}),
                ]
            )
        ]
        result = subprocess.run(
            [sys.executable, "-m", "aftercode.product", "mcp"],
            input="".join(json.dumps(m) + "\n" for m in requests),
            capture_output=True,
            text=True,
            check=True,
        )
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([r["id"] for r in rows], list(range(4)))
        self.assertEqual(len(rows[1]["result"]["tools"]), 2)
        events = json.loads(rows[2]["result"]["content"][0]["text"])
        self.assertEqual(sum(e["status"] == "warn" for e in events), 4)
        self.assertIn("error", rows[3])
        self.assertFalse(self.path.exists())
