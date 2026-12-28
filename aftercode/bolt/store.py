import json
from collections.abc import Iterator
from contextlib import closing, contextmanager
from sqlite3 import Connection

from ..scout.store import connect
from .analysis import compare
from .models import Project


@contextmanager
def database() -> Iterator[Connection]:
    with closing(connect()) as c, c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS bolt_budgets(scope TEXT PRIMARY KEY, limits_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS bolt_runs(id TEXT PRIMARY KEY, summary TEXT NOT NULL, report TEXT NOT NULL);
        """)
        yield c


def budgets(spec: Project, limits: dict | None = None) -> dict:
    with database() as c:
        if (
            spec.project_id
            and not c.execute(
                "SELECT 1 FROM projects WHERE id=?", (spec.project_id,)
            ).fetchone()
        ):
            raise ValueError("Unknown project")
        if limits is not None:
            c.execute(
                "INSERT OR REPLACE INTO bolt_budgets VALUES(?,?)",
                (spec.scope, json.dumps(limits)),
            )
            return limits
        row = c.execute(
            "SELECT limits_json FROM bolt_budgets WHERE scope=?", (spec.scope,)
        ).fetchone()
        return json.loads(row[0]) if row else {}


def save(report: dict):
    summary = {k: report[k] for k in ("id", "target", "started", "status")}
    with database() as c:
        c.execute(
            "INSERT INTO bolt_runs VALUES (?,?,?)",
            (report["id"], json.dumps(summary), json.dumps(report, allow_nan=False)),
        )
        c.execute(
            "DELETE FROM bolt_runs WHERE rowid NOT IN (SELECT rowid FROM bolt_runs ORDER BY rowid DESC LIMIT 30)"
        )


def history():
    with database() as c:
        return [
            json.loads(row[0])
            for row in c.execute("SELECT summary FROM bolt_runs ORDER BY rowid DESC")
        ]


def read(key: str, before: str | None = None) -> dict:
    with database() as c:
        row = c.execute(
            "SELECT rowid, report FROM bolt_runs WHERE id=?", (key,)
        ).fetchone()
        if not row:
            raise LookupError
        report = json.loads(row["report"])
        groups = {g["signature"]: g for g in report["groups"] if g["complete"]}
        for g in groups.values():
            g["history"] = []
        for prev in c.execute(
            "SELECT report FROM bolt_runs WHERE rowid<? ORDER BY rowid DESC",
            (row["rowid"],),
        ):
            earlier = json.loads(prev[0])
            for old in earlier["groups"]:
                group = groups.get(old["signature"])
                if not group or not old["complete"]:
                    continue
                group["history"].append(
                    {
                        "id": earlier["id"],
                        "started": earlier["started"],
                        "medians": {
                            k: s["median"]
                            for k, s in old["stats"].items()
                            if s["n"] == len(old["samples"])
                        },
                    }
                )
                if before == earlier["id"] or (
                    not before and "comparison" not in group
                ):
                    group["comparison"] = dict(id=earlier["id"], **compare(old, group))
        return report


def pixel(scope: str) -> dict | None:
    with database() as c:
        if c.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='pixel_runs'"
        ).fetchone():
            for row in c.execute("SELECT report FROM pixel_runs ORDER BY rowid DESC"):
                report = json.loads(row[0])
                for view in report["views"]:
                    if view["scope"] == scope and view["status"] == "Complete":
                        return {
                            "id": report["id"],
                            "started": report["started"],
                            "categories": sorted(
                                {i["category"] for i in view["issues"]}
                            ),
                            "count": len(view["issues"]),
                        }
    return None
