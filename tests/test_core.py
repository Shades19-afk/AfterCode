import json
import os
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from aftercode.api import app
from aftercode.engine import audit, discover


class Core(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.enterContext(
            patch.dict(os.environ, AFTERCODE_DB=str(self.root / "test.db"))
        )
        self.client = TestClient(app, headers={"X-Aftercode": "local"})

    def write(self, file, data=""):
        p = self.root / file
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(data, encoding="utf8")

    def test_framework(self):
        self.write("package.json", '{"dependencies":{"next":"1","react":"1"}}')
        self.write("pnpm-lock.yaml")
        project = discover(str(self.root))
        self.assertEqual((project.framework, project.manager), ("Next.js", "pnpm"))
        self.write("yarn.lock")
        self.assertEqual(discover(str(self.root)).manager, "Conflict")

    def test_markers(self):
        for name in ["node_modules/foo.js", ".env", "dist/out.ts", "src/test.ts"]:
            self.write(name, "// TODO sensitive")
        events = list(audit(str(self.root)))
        self.assertEqual(
            [e.location for e in events if e.status == "warn"], ["src/test.ts:1"]
        )
        self.assertNotIn("sensitive", str(events))

    def test_unreadable(self):
        self.write("package.json", "bad")
        self.assertIn("error", [e.status for e in audit(str(self.root))])

    def test_sample(self):
        self.assertEqual(sum(e.status == "warn" for e in audit("examples/tiny")), 4)

    def test_persistence(self):
        api = "/api/projects"
        folder = {"path": str(self.root)}
        key = self.client.post(api, json=folder).json()["id"]
        self.assertEqual(self.client.post(api, json=folder).json()["id"], key)
        self.write("requirements.txt")
        response = self.client.post(f"{api}/{key}/scan")
        self.assertEqual(response.status_code, 200)
        item = TestClient(app).get(api).json()[0]
        self.assertEqual(item["framework"], "Python")
        self.assertEqual(len(item["events"]), len(response.text.splitlines()))

    def test_errors(self):
        self.assertEqual(
            self.client.post("/api/projects", json={"path": ""}).status_code, 400
        )
        self.assertEqual(self.client.post("/api/projects/99/scan").status_code, 404)
        self.assertEqual(
            TestClient(app).post("/api/projects", json={"path": "."}).status_code, 403
        )

    def test_upgrade_once(self):
        report = [e.model_dump() for e in audit("examples/tiny")]
        with closing(sqlite3.connect(self.root / "test.db")) as c, c:
            c.execute(
                "CREATE TABLE projects(id INTEGER PRIMARY KEY,path TEXT UNIQUE,framework TEXT,manager TEXT,report TEXT DEFAULT '[]')"
            )
            c.executemany(
                "INSERT INTO projects VALUES(?,?,?,?,?)",
                [
                    (7, str(self.root), "Node.js", "npm", json.dumps(report)),
                    (8, "unscanned", "Unknown", "Unknown", "[]"),
                ],
            )
        for _ in range(2):
            client = TestClient(app)
            self.assertEqual(client.get("/api/projects").json()[1]["events"], report)
            runs = client.get("/api/projects/7/runs").json()
            self.assertEqual(len(runs), 1)
            self.assertEqual(runs[0]["warnings"], 4)
            self.assertEqual(client.get("/api/projects/8/runs").json(), [])

    def test_compare(self):
        self.write("package.json", "{}")
        self.write("a.js", "// TODO")
        self.write("main.js", "function main() {}")
        key = self.client.post("/api/projects", json={"path": str(self.root)}).json()[
            "id"
        ]
        base = f"/api/projects/{key}"

        def scan():
            self.assertEqual(self.client.post(base + "/scan").status_code, 200)
            return self.client.get(base + "/runs").json()[0]["id"]

        def diff(a, b):
            return self.client.get(f"{base}/compare?before={a}&after={b}").json()

        first, second = scan(), scan()
        self.assertEqual(len(diff(first, second)["persistent"]), 4)
        self.write("a.js", "// done")
        self.write("b.js", "// FIXME")
        third = scan()
        changes = diff(first, third)
        self.assertEqual([e["location"] for e in changes["resolved"]], ["a.js:1"])
        self.assertEqual([e["location"] for e in changes["new"]], ["b.js:1"])
        self.assertEqual(len(changes["persistent"]), 3)
        self.write("b.js", "x" * 256001)
        fourth = scan()
        partial = diff(third, fourth)
        self.assertEqual(partial["resolved"], [])
        self.assertEqual(partial["unverified"][0]["location"], "b.js:1")
        self.assertEqual(
            self.client.get(f"{base}/compare?before={third}&after={first}").status_code,
            400,
        )
        other = self.client.post(
            "/api/projects", json={"path": "examples/tiny"}
        ).json()["id"]
        self.client.post(f"/api/projects/{other}/scan")
        other_run = self.client.get(f"/api/projects/{other}/runs").json()[0]["id"]
        self.assertEqual(
            self.client.get(
                f"{base}/compare?before={first}&after={other_run}"
            ).status_code,
            404,
        )
