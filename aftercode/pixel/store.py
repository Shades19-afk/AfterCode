"""Local PNGs and metadata. Approved snapshots survive run retention."""

import json
from collections.abc import Iterator
from contextlib import closing, contextmanager
from hashlib import sha256
from sqlite3 import Connection

from ..scout.models import now
from ..scout.store import connect
from .models import Audit, Device


@contextmanager
def database() -> Iterator[Connection]:
    with closing(connect()) as c, c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS pixel_runs(id TEXT PRIMARY KEY, report TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS pixel_frames(run TEXT,device TEXT,kind TEXT,image BLOB NOT NULL,
          PRIMARY KEY(run,device,kind));
        CREATE TABLE IF NOT EXISTS pixel_refs(scope TEXT,version INTEGER,created TEXT,run TEXT,image BLOB NOT NULL,
          PRIMARY KEY(scope,version),UNIQUE(scope,run));
        """)
        yield c


def scope(spec: Audit, d: Device) -> str:
    workflow = spec.workflow()
    payload = [spec.url, d.key, workflow.model_dump() if workflow else None]
    return sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def latest(key: str):
    with database() as c:
        return c.execute(
            "SELECT version,image FROM pixel_refs WHERE scope=? ORDER BY version DESC LIMIT 1",
            (key,),
        ).fetchone()


def save(report: dict, frames: dict[tuple[str, str], bytes]) -> None:
    with database() as c:
        c.execute(
            "INSERT INTO pixel_runs VALUES (?,?)", (report["id"], json.dumps(report))
        )
        c.executemany(
            "INSERT INTO pixel_frames VALUES (?,?,?,?)",
            ((report["id"], d, k, data) for (d, k), data in frames.items()),
        )
        c.execute(
            "DELETE FROM pixel_runs WHERE rowid NOT IN (SELECT rowid FROM pixel_runs ORDER BY rowid DESC LIMIT 20)"
        )
        c.execute(
            "DELETE FROM pixel_frames WHERE run NOT IN (SELECT id FROM pixel_runs)"
        )


def history():
    with database() as c:
        return [
            {k: r[k] for k in ("id", "url", "started", "status")}
            for row in c.execute("SELECT report FROM pixel_runs ORDER BY rowid DESC")
            for r in [json.loads(row[0])]
        ]


def read(run: str) -> dict:
    with database() as c:
        row = c.execute("SELECT report FROM pixel_runs WHERE id=?", (run,)).fetchone()
        if not row:
            raise LookupError
        report = json.loads(row[0])
        for view in report["views"]:
            view["versions"] = [
                dict(v)
                for v in c.execute(
                    "SELECT version,created,run FROM pixel_refs WHERE scope=? ORDER BY version DESC",
                    (view["scope"],),
                )
            ]
        return report


def view_for(run: str, device: str) -> dict:
    for view in read(run)["views"]:
        if view["device"] == device:
            return view
    raise LookupError


def approve(run: str, device: str):
    view = view_for(run, device)
    if view["notes"] or view["status"] != "Complete":
        raise ValueError("Only complete captures can be approved")
    key = view["scope"]
    with database() as c:
        c.execute("BEGIN IMMEDIATE")
        version = c.execute(
            "SELECT COALESCE(MAX(version),0)+1 FROM pixel_refs WHERE scope=?", (key,)
        ).fetchone()[0]
        changed = c.execute(
            """INSERT OR IGNORE INTO pixel_refs
            SELECT ?,?,?,run,image FROM pixel_frames WHERE run=? AND device=? AND kind='current'""",
            (key, version, now(), run, device),
        )
        if not changed.rowcount:
            raise ValueError("Already approved or expired")
    return version


def image(run: str, device: str, kind: str) -> bytes:
    with database() as c:
        if kind.startswith("v") and kind[1:].isdigit():
            key = view_for(run, device)["scope"]
            row = c.execute(
                "SELECT image FROM pixel_refs WHERE scope=? AND version=?",
                (key, kind[1:]),
            ).fetchone()
        else:
            row = c.execute(
                "SELECT image FROM pixel_frames WHERE run=? AND device=? AND kind=?",
                (run, device, kind),
            ).fetchone()
        if not row:
            raise LookupError
        return bytes(row[0])
