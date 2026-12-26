"""Synthetic log fixtures. Expected rule, original line number, expected evidence."""

import io
import json
import os
import sqlite3
import subprocess
import sys
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from aftercode.api import app
from aftercode.ingest import MAX_BYTES
from aftercode.orbit import analyze
from aftercode.rules import RULES

CASES = [
    ("npm error code E404\nnpm error 404 Package not found", "deps.missing", 1, "E404"),
    (
        "npm ci\nnpm ERR! code ERESOLVE\nnpm ERR! unable to resolve dependency tree",
        "deps.conflict",
        2,
        "ERESOLVE",
    ),
    (
        "pnpm install\n ERR_PNPM_OUTDATED_LOCKFILE  Cannot install with frozen lockfile",
        "deps.conflict",
        2,
        "OUTDATED_LOCKFILE",
    ),
    (
        'yarn install v1.22.22\nerror Couldn\'t find package "example-lib" on the "npm" registry.',
        "deps.missing",
        2,
        "example-lib",
    ),
    (
        "Running build\n./app/page.tsx:7:3\nModule not found: Can't resolve './cart'\nError: Command npm run build exited with 1",
        "module.missing",
        3,
        "cart",
    ),
    (
        "[11:12:13.222] Running build\n\nsrc/index.ts(4,9): error TS2322: Type 'string' is not assignable to type 'number'.",
        "typescript.compile",
        3,
        "TS2322",
    ),
    (
        "src/index.ts:9:1 - error TS2305: Module 'lib' has no exported member 'get'.",
        "import.invalid",
        1,
        "get",
    ),
    (
        "Error: Environment variable not found: DATABASE_URL.",
        "config.environment",
        1,
        "DATABASE_URL",
    ),
    (
        "Error: Missing required environment variable API_KEY",
        "config.environment",
        1,
        "API_KEY",
    ),
    (
        "npm error code EBADENGINE\nnpm error Unsupported engine",
        "runtime.version",
        1,
        "EBADENGINE",
    ),
    ('Error: Command "npm run build" exited with 1', "build.command", 1, "exited"),
    (
        "pytest -q\nFAILED tests/test_api.py::test_post - AssertionError: expected 200",
        "tests.failed",
        2,
        "test_post",
    ),
    (
        "vitest run\n FAIL  src/user.test.ts > saves name\nAssertionError: expected false to be true",
        "tests.failed",
        2,
        "saves",
    ),
    ("Error: connect ECONNREFUSED 127.0.0.1:5432", "database.connection", 1, "5432"),
    (
        "prisma migrate deploy\nError: P3018\nA migration failed to apply.",
        "database.migration",
        2,
        "P3018",
    ),
    (
        "FATAL ERROR: Reached heap limit Allocation failed - JavaScript heap out of memory\nELIFECYCLE Command failed",
        "resource.memory",
        1,
        "heap limit",
    ),
    (
        "Error: The job running on runner has exceeded the maximum execution time of 60 minutes.",
        "resource.timeout",
        1,
        "60 minutes",
    ),
    (
        "#3 [stage 1/2] COPY ./dist /srv\nERROR: failed to solve: failed to compute cache key: dist not found",
        "docker.build",
        2,
        "cache key",
    ),
    (
        "Dockerfile:7\nERROR: failed to solve: process did not complete successfully: exit code: 1",
        "docker.exit",
        2,
        "failed to solve",
    ),
    (
        '[12:18:14.233] Error: No Output Directory named "public" found after the Build completed.',
        "deploy.configuration",
        1,
        "public",
    ),
    (
        "pip install -r requirements.txt\nERROR: No matching distribution found for libxyz",
        "python.dependency",
        2,
        "libxyz",
    ),
    (
        "ERROR: ResolutionImpossible: conflicting dependencies",
        "deps.conflict",
        1,
        "ResolutionImpossible",
    ),
    (
        "  File \"app/main.py\", line 12, in <module>\nModuleNotFoundError: No module named 'fastapi'",
        "python.import",
        2,
        "fastapi",
    ),
    (
        "ImportError: cannot import name 'Config' from 'app'",
        "python.import",
        1,
        "Config",
    ),
    ("Error: Process completed with exit code 1.", "pipeline.exit", 1, "exit code"),
    ("##[error]Unexpected lunar condition", "log.unknown", 1, "lunar"),
    (
        "npm WARN deprecated legacy@0.1\nFailed to compile.\nsrc/a.ts:17:8 - error TS1005: ';' expected\nError: Process completed with exit code 1.",
        "typescript.compile",
        3,
        "TS1005",
    ),
    (
        "npm run build\nModule not found: Can't resolve 'alpha'\nsrc/b.ts(1,2): error TS1234: Wrong type\nCommand failed with exit code 1",
        "module.missing",
        2,
        "alpha",
    ),
    (
        "2026-04-01T10:03:00+02:00 \x1b[31merror TS2345: Argument mismatch\x1b[0m\n2026-04-01T10:03:02+02:00 error TS2345: Argument mismatch",
        "typescript.compile",
        1,
        "TS2345",
    ),
    (
        "::error file=src/cart.ts,line=43,col=5::error TS2322: Wrong type",
        "typescript.compile",
        1,
        "cart.ts",
    ),
    (
        "API_TOKEN=topsecret\nError: Cannot find module 'vite'",
        "module.missing",
        2,
        "vite",
    ),
]


class Orbit(unittest.TestCase):
    def test_edge_cases(self):
        runtime = analyze(b"Error: Unsupported Node.js version: 14.x")
        self.assertIsNone(runtime.findings[0].file)
        self.assertEqual(
            analyze(b"Build succeeded\nDeploying artifacts").status, "inconclusive"
        )
        self.assertEqual(
            analyze(b"Command completed with exit code 0\nBuild succeeded").status,
            "success",
        )
        self.assertEqual(
            analyze(b"npm error Missing script: build").findings[0].rule, "build.script"
        )
        self.assertEqual(
            analyze(b"Process completed with exit code 137").findings[0].role,
            "termination",
        )
        with self.assertRaises(ValueError):
            analyze("\n".join(f"Error: unknown {i}" for i in range(201)).encode())
        report = analyze(
            b"::add-mask::testvalue\noutput testvalue\nHOME: hidden\nFile \"abc.py\", line 3\n    client.connect('hidden')\nError: Unsupported engine"
        )
        self.assertNotIn("testvalue", report.model_dump_json())
        self.assertNotIn("hidden", report.model_dump_json())

    def test_v1_upgrade(self):
        from aftercode.api import db

        with (
            TemporaryDirectory() as folder,
            patch.dict(os.environ, AFTERCODE_DB=str(Path(folder) / "legacy.db")),
        ):
            with closing(db()) as c, c:
                c.execute("DROP TABLE investigations")
                c.execute("PRAGMA user_version=1")
                c.execute("INSERT INTO projects(id,path) VALUES(9,'sample')")
                c.execute("INSERT INTO runs VALUES(1,9,'[]','2026-01-01',0,1)")
            for _ in range(2):
                with closing(db()) as c:
                    self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 2)
                    self.assertEqual(
                        c.execute("SELECT project_id FROM runs").fetchone()[0], 9
                    )
                    self.assertEqual(
                        c.execute("SELECT count(*) FROM investigations").fetchone()[0],
                        0,
                    )

    def test_labeled_logs(self):
        self.assertEqual(len({r.id for r in RULES}), len(RULES))
        for log, expected, line, excerpt in CASES:
            with self.subTest(expected=expected, line=line):
                report = analyze(log.encode())
                self.assertEqual(report.status, "failed")
                f = report.findings[0]
                self.assertEqual(f.rule, expected)
                self.assertTrue(
                    any(e.number == line and excerpt in e.text for e in f.evidence)
                )
                self.assertEqual(
                    f.role,
                    {
                        "build.command": "insufficient",
                        "docker.exit": "insufficient",
                        "pipeline.exit": "termination",
                        "log.unknown": "insufficient",
                    }.get(expected, "primary"),
                )
                self.assertTrue(f.verify and f.solution and f.justification)
                self.assertIn(
                    f.stage, [s.name for s in report.stages if s.status == "failed"]
                )

    def test_signal_quality(self):
        for text, status in [
            ("[14:25:01.201] Build Completed in /vercel/output [23s]", "success"),
            ("Tests passed · 0 failures · 0 warnings", "success"),
            ("npm run build\nFound 0 errors.\nBuild completed successfully", "success"),
            (
                "npm WARN deprecated legacy\nProcess completed with exit code 0",
                "success",
            ),
            ("npm WARN old version", "inconclusive"),
            ("starting build ...", "inconclusive"),
            ("{[?? <<\x1b[33m", "inconclusive"),
        ]:
            with self.subTest(log=text):
                report = analyze(text.encode())
                self.assertEqual(report.status, status)
                self.assertFalse(any(f.severity == "error" for f in report.findings))
        for data in (
            b"",
            b" \n",
            b"\xff",
            b"\x00",
            b"a" * 4097,
            b"x\n" * 20001,
            b"PK\x03\x04bad",
        ):
            with self.assertRaises(ValueError):
                analyze(data)

    def test_correlation_and_locations(self):
        f = analyze(CASES[26][0].encode()).findings
        self.assertEqual((f[0].file, f[0].line), ("src/a.ts", 17))
        self.assertEqual(f[1].role, "warning")
        self.assertIn(f[2].id, f[0].related)
        self.assertIn(f[-1].id, f[0].related)
        self.assertEqual(f[-1].role, "termination")
        multiple = analyze(CASES[27][0].encode()).findings
        self.assertEqual(multiple[1].role, "secondary")
        f = analyze(CASES[28][0].encode()).findings
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0].occurrences, 2)
        self.assertEqual(f[0].evidence[0].time, "2026-04-01T08:03:00.000+00:00")
        for i, path, num in [
            (4, "./app/page.tsx", 7),
            (5, "src/index.ts", 4),
            (22, "app/main.py", 12),
            (29, "src/cart.ts", 43),
        ]:
            item = analyze(CASES[i][0].encode()).findings[0]
            self.assertEqual((item.file, item.line), (path, num))

    def test_archive(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("job/1_setup.txt", "npm ci")
            z.writestr("../2_build.txt", "next build\nError: Cannot find module 'lib'")
        item = analyze(buf.getvalue()).findings[0]
        self.assertEqual((item.evidence[0].part, item.evidence[0].number), (2, 2))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("job.txt", "a" * (MAX_BYTES + 1))
        with self.assertRaises(ValueError):
            analyze(buf.getvalue())

    def test_storage_and_redaction(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "db"
            with patch.dict(os.environ, AFTERCODE_DB=str(path)):
                endpoint = "/api/investigations"
                log = """Authorization: Bearer leak123
DATABASE_URL=postgres://me:leak123@host:5432/db
MY_VAR=leak123
Cookie: session=leak123
{"password":"leak123"}
-----BEGIN PRIVATE KEY-----
leak123
-----END PRIVATE KEY-----
Error: token=leak123
Error: connect ECONNREFUSED postgres://me:leak123@host:5432/db
Error: ghp_leak1234567890
> 34 | const secret = 'leak123'
src/main.ts:1:3 error TS2322: Unexpected input"""
                with TestClient(app, headers={"X-Aftercode": "local"}) as client:
                    self.assertEqual(
                        client.post(endpoint, content=b"").status_code, 400
                    )
                    self.assertEqual(
                        client.post(
                            endpoint, content=b"x" * (MAX_BYTES + 1)
                        ).status_code,
                        413,
                    )
                    result = client.post(endpoint, content=log)
                    self.assertEqual(result.status_code, 200)
                    self.assertNotIn("leak123", result.text)
                    self.assertEqual(
                        result.json()["report"]["findings"][0]["rule"],
                        "typescript.compile",
                    )
                with TestClient(app) as client:
                    self.assertEqual(
                        client.post(endpoint, content=log).status_code, 403
                    )
                    self.assertEqual(len(client.get(endpoint).json()), 1)
                    self.assertEqual(client.get(endpoint + "/1").json(), result.json())
                    self.assertEqual(client.get(endpoint + "/2").status_code, 404)
                with closing(sqlite3.connect(path)) as c:
                    self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 2)
                    self.assertNotIn(
                        "leak123",
                        str(c.execute("SELECT * FROM investigations").fetchall()),
                    )

    def test_cli(self):
        command = [sys.executable, "-m", "aftercode", "diagnose"]
        data = b"error TS2322: mismatch"
        result = subprocess.run(
            [*command, "-", "--json"], input=data, capture_output=True, check=True
        )
        self.assertEqual(
            json.loads(result.stdout)["findings"][0]["rule"], "typescript.compile"
        )
        with TemporaryDirectory() as folder:
            path = Path(folder) / "build.log"
            path.write_bytes(data)
            out = subprocess.check_output([*command, str(path)])
            self.assertIn(b"TS2322", out)
