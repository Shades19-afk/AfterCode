import json
from contextlib import closing
from hashlib import sha1
from pathlib import Path
from time import monotonic

from ..scout.models import now
from ..scout.store import connect
from .boundary import read, registered, sha, walk
from .gitinfo import changes
from .syntax import parse

VERSION = 1


def database():
    c = connect()
    with c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS code_files(project INTEGER,path TEXT,body TEXT,PRIMARY KEY(project,path))"
        )
        c.execute(
            "CREATE TABLE IF NOT EXISTS code_state(project INTEGER PRIMARY KEY,body TEXT)"
        )
    return c


def load(project: int) -> tuple[dict, dict]:
    with closing(database()) as c:
        c.execute("BEGIN")
        row = c.execute(
            "SELECT body FROM code_state WHERE project=?", (project,)
        ).fetchone()
        state = json.loads(row[0]) if row else {}
        if state.get("version") != VERSION:
            return {}, {}
        files = {
            r[0]: json.loads(r[1])
            for r in c.execute(
                "SELECT path,body FROM code_files WHERE project=? ORDER BY path",
                (project,),
            )
        }
    return files, state


def delete(project: int):
    with closing(database()) as c, c:
        c.execute("DELETE FROM code_files WHERE project=?", (project,))
        c.execute("DELETE FROM code_state WHERE project=?", (project,))


def build(project: int, progress: dict, rebuild: bool = False) -> dict:
    root = registered(project)
    start = monotonic()
    previous = {} if rebuild else load(project)[0]
    files: dict[str, dict] = {}
    changed = set()
    count = size = 0
    paths = list(walk(root))
    if len(paths) > 2000:
        raise ValueError("File budget exceeded")
    progress.update(total=len(paths), done=0, reused=0, parsed=0, skipped=0, errors=0)
    for path in paths:
        progress["done"] += 1
        try:
            data = read(root, path)
        except (ValueError, OSError):
            progress["skipped"] += 1
            continue
        size += len(data)
        if size > 24 * 1024 * 1024 or monotonic() - start > 90:
            raise ValueError("Index budget exceeded")
        if path in previous and previous[path]["revision"] == sha(data):
            files[path] = previous[path]
            progress["reused"] += 1
        else:
            try:
                item = parse(path, data)
            except (SyntaxError, ValueError, RecursionError):
                progress["errors"] += 1
                continue
            blob = data.replace(b"\r\n", b"\n")
            item["git_hash"] = sha1(
                b"blob " + str(len(blob)).encode() + b"\0" + blob, usedforsecurity=False
            ).hexdigest()
            files[path] = item
            changed.add(path)
            progress["parsed"] += 1
        count += len(files[path]["chunks"])
        if count > 16000:
            raise ValueError("Symbol budget exceeded")
    git = changes(root, files)
    state = {
        **progress,
        "version": VERSION,
        "git": git,
        "at": now(),
        "ms": round((monotonic() - start) * 1000, 2),
        "removed": len(previous.keys() - files.keys()),
    }
    state.pop("running", None)
    if root != registered(project):
        raise ValueError("Changed project")
    with closing(database()) as c, c:
        if rebuild or not previous:
            c.execute("DELETE FROM code_files WHERE project=?", (project,))
        c.executemany(
            "DELETE FROM code_files WHERE project=? AND path=?",
            [(project, p) for p in previous.keys() - files.keys()],
        )
        c.executemany(
            "INSERT OR REPLACE INTO code_files VALUES(?,?,?)",
            [(project, p, json.dumps(files[p])) for p in changed],
        )
        c.execute(
            "INSERT OR REPLACE INTO code_state VALUES(?,?)",
            (project, json.dumps(state)),
        )
    return state


def fresh(project: int, path: str, revision: str) -> bytes:
    data = read(registered(project), path)
    if sha(data) != revision:
        raise ValueError("Stale source")
    return data


def excerpt(project: int, chunk: dict) -> str:
    data = fresh(project, chunk["path"], chunk["revision"])
    return "\n".join(
        data.decode("utf-8-sig").split("\n")[chunk["start"] - 1 : chunk["end"]]
    )[:12000]


def current(root: Path, files: dict) -> tuple[dict, bool]:
    valid: dict[str, dict] = {}
    stale = False
    size = 0
    for count, path in enumerate(walk(root), 1):
        if count > 2000 or size > 24 * 1024 * 1024:
            return valid, True
        try:
            data = read(root, path)
        except (OSError, ValueError):
            continue
        size += len(data)
        if path in files and sha(data) == files[path]["revision"]:
            valid[path] = files[path]
        else:
            stale = True
    return valid, stale or len(valid) != len(files)
