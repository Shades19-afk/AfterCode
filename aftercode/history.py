import json
import sqlite3

from .engine import Event


def migrate(c: sqlite3.Connection) -> None:
    if c.execute("PRAGMA user_version").fetchone()[0] >= 1:
        return
    with c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("PRAGMA user_version").fetchone()[0] >= 1:
            return
        c.execute("""CREATE TABLE runs(
            id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
            report TEXT NOT NULL, finished_at TEXT NOT NULL,
            warnings INTEGER NOT NULL, partial INTEGER NOT NULL)""")
        c.execute("CREATE INDEX project_runs ON runs(project_id, id)")
        for key, report in c.execute("SELECT id, report FROM projects"):
            if report and json.loads(report):
                save(c, key, report)
        c.execute("PRAGMA user_version = 1")


def save(c: sqlite3.Connection, key: int, report: str) -> None:
    events = [Event.model_validate(e) for e in json.loads(report)]
    passed = {(e.agent, e.check) for e in events if e.status == "pass"}
    partial = any(e.status in ("skip", "error") for e in events) or not {
        ("Atlas", "Project discovery"),
        ("Sherlock", "Source inventory"),
    }.issubset(passed)
    c.execute(
        "INSERT INTO runs(project_id,report,finished_at,warnings,partial) VALUES(?,?,?,?,?)",
        (key, report, events[-1].at, sum(e.status == "warn" for e in events), partial),
    )


def compare(before: str, after: str, partial: bool) -> dict[str, list[Event]]:
    def warnings(report: str) -> dict[tuple[str, str, str], Event]:
        events = map(Event.model_validate, json.loads(report))
        return {(e.agent, e.check, e.location): e for e in events if e.status == "warn"}

    old, current = warnings(before), warnings(after)
    checked = {(e["agent"], e["check"]) for e in json.loads(after)}
    result: dict[str, list[Event]] = {
        k: [] for k in ("new", "persistent", "resolved", "unverified")
    }
    for key, event in current.items():
        result["persistent" if key in old else "new"].append(event)
    for key, event in old.items():
        if key not in current:
            covered = key[:2] in checked or key[:2] == (
                "Sherlock",
                "Possible unfinished work",
            )
            result["resolved" if covered and not partial else "unverified"].append(
                event
            )
    return result
