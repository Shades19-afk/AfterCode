import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from .models import Definition, Report


def connect() -> sqlite3.Connection:
    from ..api import db

    c: sqlite3.Connection = db()
    c.row_factory = sqlite3.Row
    with c:
        c.execute("""CREATE TABLE IF NOT EXISTS scout_library(
         id INTEGER PRIMARY KEY, project_id INTEGER REFERENCES projects(id), scenario TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS scout_runs(
         id TEXT PRIMARY KEY, started_at TEXT NOT NULL, name TEXT NOT NULL,
         status TEXT NOT NULL, duration_ms INTEGER NOT NULL, report TEXT NOT NULL)""")
    return c


def directory(key: str) -> Path:
    if not re.fullmatch("[a-f0-9]{32}", key):
        raise ValueError("Invalid execution ID")
    database = Path(
        os.getenv("AFTERCODE_DB", str(Path.home() / ".aftercode/projects.db"))
    )
    root = Path(
        os.getenv("AFTERCODE_ARTIFACTS", str(database.parent / "scout-artifacts"))
    ).resolve()
    path = root / key
    if path.resolve() != path:
        raise ValueError("Invalid artifact location")
    return path


def save_definition(d: Definition, key: int | None = None) -> int:
    with closing(connect()) as c, c:
        if (
            d.project_id
            and not c.execute(
                "SELECT id FROM projects WHERE id=?", (d.project_id,)
            ).fetchone()
        ):
            raise ValueError("Unknown project")
        args = (d.project_id, d.scenario.model_dump_json())
        if key is None:
            return (
                c.execute(
                    "INSERT INTO scout_library(project_id,scenario) VALUES(?,?)", args
                ).lastrowid
                or 0
            )
        if not c.execute(
            "UPDATE scout_library SET project_id=?,scenario=? WHERE id=?", (*args, key)
        ).rowcount:
            raise ValueError("Unknown scenario")
        return key


def definitions() -> list[dict]:
    with closing(connect()) as c:
        return [
            dict(row) | {"scenario": json.loads(row["scenario"])}
            for row in c.execute("SELECT * FROM scout_library ORDER BY id DESC")
        ]


def history() -> list[dict]:
    with closing(connect()) as c:
        return [
            dict(r)
            for r in c.execute(
                "SELECT id,name,status,duration_ms,started_at FROM scout_runs ORDER BY started_at DESC"
            )
        ]


def read(key: str) -> dict:
    with closing(connect()) as c:
        row = c.execute("SELECT report FROM scout_runs WHERE id=?", (key,)).fetchone()
    if not row:
        raise LookupError
    return json.loads(row[0])


def remove(key: str) -> None:
    data = read(key)
    root = directory(key)
    for name in data["artifacts"]:
        if re.fullmatch(r"[\w-]+\.(?:jpg|webm|zip)", name):
            (root / name).unlink(missing_ok=True)
    if root.exists() and not any(root.iterdir()):
        root.rmdir()
    data["artifacts"] = []
    data["frame"] = 0
    for step in data["steps"]:
        step["screenshot"] = ""
    with closing(connect()) as c, c:
        c.execute("UPDATE scout_runs SET report=? WHERE id=?", (json.dumps(data), key))


def limit(name: str, default: int) -> int:
    value = os.getenv(name, "")
    return int(value) if value.isdecimal() and len(value) < 6 else default


def save(r: Report) -> None:
    name = r.config.scenario.name if r.config.scenario else "Page baseline"
    with closing(connect()) as c, c:
        c.execute(
            "INSERT OR REPLACE INTO scout_runs VALUES(?,?,?,?,?,?)",
            (r.id, r.started_at, name, r.status, r.duration_ms, r.model_dump_json()),
        )
    count = limit("AFTERCODE_KEEP_RUNS", 20)
    budget = limit("AFTERCODE_ARTIFACT_MB", 500) * 1024 * 1024
    for item in history():
        key = item["id"]
        folder = directory(key)
        if folder.exists():
            size = sum(f.stat().st_size for f in folder.iterdir() if f.is_file())
            if count <= 0 or size > budget:
                remove(key)
                if key == r.id:
                    r.artifacts = []
                    for step in r.steps:
                        step.screenshot = ""
            else:
                budget -= size
                count -= 1
