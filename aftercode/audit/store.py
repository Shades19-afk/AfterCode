import json
from collections.abc import Iterator
from contextlib import closing, contextmanager
from sqlite3 import Connection

from ..scout.store import connect


@contextmanager
def database() -> Iterator[Connection]:
    with closing(connect()) as c, c:
        c.execute("""CREATE TABLE IF NOT EXISTS centre_runs(
            id TEXT PRIMARY KEY,scope TEXT NOT NULL,status TEXT NOT NULL,
            started TEXT NOT NULL,report TEXT NOT NULL)""")
        yield c


def resolve(key: int) -> str:
    with database() as c:
        result = c.execute("SELECT path FROM projects WHERE id=?", (key,)).fetchone()
        if result is None:
            raise ValueError("Unknown registered project")
        return result[0]


def save(r: dict):
    with database() as c:
        c.execute(
            """INSERT INTO centre_runs VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
             status=excluded.status, report=excluded.report""",
            (
                r["id"],
                r["scope"],
                r["status"],
                r["started"],
                json.dumps(r, allow_nan=False),
            ),
        )
        c.execute("""DELETE FROM centre_runs WHERE rowid IN (
            SELECT rowid FROM centre_runs WHERE status NOT IN ('queued','running')
            ORDER BY rowid DESC LIMIT -1 OFFSET 40)""")


def recover(r: dict, active: set[str]) -> dict:
    if r["status"] in {"queued", "running"} and r["id"] not in active:
        r["status"] = "interrupted"
        for row in r["areas"]:
            if row["status"] in {"running", "queued"}:
                row.update(
                    status="inconclusive" if row["status"] == "running" else "skipped",
                    note="Worker interrupted. Review and start a new run.",
                )
    return r


def history(active: set[str]) -> list:
    with database() as c:
        rows = c.execute(
            "SELECT id,scope,started,status FROM centre_runs ORDER BY rowid DESC LIMIT 48"
        )
        result = [dict(row) for row in rows]
        for item in result:
            if item["status"] in {"running", "queued"} and item["id"] not in active:
                item["status"] = "interrupted"
        return result


def comparison(earlier: dict, current: dict) -> dict:
    if earlier["scope"] != current["scope"]:
        raise ValueError("Select a compatible prior audit")

    def index(r):
        return {i["fingerprint"]: i for area in r["areas"] for i in area["findings"]}

    a, b = index(earlier), index(current)

    def supported(r: dict, i: dict) -> bool:
        return any(
            area["status"] == "tested"
            and all(area[k] == i[k] for k in ("module", "profile", "phase"))
            for area in r["areas"]
        )

    out: dict = {
        "before": earlier["id"],
        "new": [],
        "recurring": [],
        "absent": [],
        "unverified": [],
    }
    for key in sorted(a.keys() | b.keys()):
        issue = b.get(key) or a[key]
        change = "recurring" if key in a and key in b else "unverified"
        if key not in a and supported(earlier, issue):
            change = "new"
        if key not in b and supported(current, issue):
            change = "absent"
        out[change].append(
            {
                k: issue[k]
                for k in ("fingerprint", "title", "module", "profile", "level")
            }
        )
    return out


def read(key: str, active: set[str], before: str | None = None) -> dict:
    with database() as c:
        row = c.execute(
            "SELECT rowid,report FROM centre_runs WHERE id=?", (key,)
        ).fetchone()
        if not row:
            raise LookupError
        r = recover(json.loads(row["report"]), active)
        candidates = c.execute(
            "SELECT id FROM centre_runs WHERE scope=? AND rowid<? ORDER BY rowid DESC",
            (r["scope"], row["rowid"]),
        )
        r["previous"] = [v[0] for v in candidates]
        if before and before not in r["previous"]:
            raise ValueError("Choose an earlier compatible audit")
        if r["previous"]:
            prior = c.execute(
                "SELECT report FROM centre_runs WHERE id=?",
                (before or r["previous"][0],),
            ).fetchone()
            r["comparison"] = comparison(recover(json.loads(prior[0]), active), r)
        return r
