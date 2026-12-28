"""Local proposal metadata and bounded, private source copies. No checkout or execution."""

import os
import re
import threading
from pathlib import Path

from ..audit.store import database
from ..intelligence.boundary import LIMIT, link, registered, sha
from .context import Context, check_live, investigation, source
from .integrity import Refusal, block, changes, path_ok, validate
from .models import (
    Attempt,
    CandidateView,
    JudgeInput,
    Objective,
    Proposal,
    Replacement,
    Snapshot,
)

LOCK = threading.RLock()


def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS forge_history(
        id TEXT PRIMARY KEY, project INTEGER, available INTEGER, metadata TEXT, edit_hash TEXT)""")


def history(project: int) -> list[Proposal]:
    with database() as c:
        init(c)
        rows = c.execute(
            "SELECT metadata FROM forge_history WHERE project=? ORDER BY rowid DESC",
            (project,),
        )
        return [Proposal.model_validate_json(row[0]) for row in rows]


def get(key: str) -> tuple[Proposal, str]:
    with database() as c:
        init(c)
        row = c.execute(
            "SELECT metadata,edit_hash FROM forge_history WHERE id=?", (key,)
        ).fetchone()
        if not row:
            raise LookupError
        return Proposal.model_validate_json(row[0]), row[1]


def save(p: Proposal, edit_hash: str):
    with database() as c:
        init(c)
        c.execute(
            """INSERT INTO forge_history VALUES(?,?,?,?,?) ON CONFLICT(id)
            DO UPDATE SET available=excluded.available,metadata=excluded.metadata""",
            (p.id, p.project, int(p.available), p.model_dump_json(), edit_hash),
        )
        c.execute("""DELETE FROM forge_history WHERE available=0 AND rowid IN
            (SELECT rowid FROM forge_history WHERE available=0 ORDER BY rowid DESC LIMIT -1 OFFSET 200)""")


def directory(key: str, create=False) -> Path:
    if not re.fullmatch("[a-f0-9]{32}", key):
        raise Refusal("Invalid workspace ID.")
    with database() as c:
        init(c)
        db = Path(c.execute("PRAGMA database_list").fetchone()[2])
        base = db.parent / (".aftercode-forge-" + sha(db.name.encode())[:12])
        for row in c.execute("SELECT path FROM projects"):
            root = Path(row[0]).resolve()
            if base.is_relative_to(root) or root.is_relative_to(base):
                raise Refusal("Keep the AfterCode data folder separate from projects.")
        if (
            create
            and c.execute(
                "SELECT count(*) FROM forge_history WHERE available=1"
            ).fetchone()[0]
            >= 32
        ):
            raise Refusal("Workspace limit reached. Delete a previous copy.")
    if not base.is_absolute() or base.parent.resolve(strict=True) != base.parent:
        raise Refusal("Invalid data location.")
    if create:
        base.mkdir(mode=0o700, exist_ok=True)
    if link(base) or base.resolve(strict=True) != base:
        raise Refusal("Linked workspace.")
    root = base / key
    if create:
        root.mkdir(mode=0o700)
    if link(root) or root.resolve(strict=True) != root:
        raise Refusal("Linked workspace.")
    return root


def checked(root: Path, name: str, create=False) -> Path:
    p = root
    for part in name.split("/"):
        if not part or part in (".", "..") or any(c in part for c in "\\:"):
            raise Refusal("Unsafe workspace path.")
        p = p / part
        if create and p != root / name:
            p.mkdir(mode=0o700, exist_ok=True)
        if p.resolve() != p or (p.exists() and link(p)):
            raise Refusal("Unexpected workspace link.")
    return p


def read_copy(root: Path, name: str, revision: str) -> bytes:
    p = checked(root, name)
    if not p.is_file() or p.stat().st_nlink != 1:
        raise Refusal("Unexpected workspace file.")
    with p.open("rb") as f:
        if not os.path.samestat(os.fstat(f.fileno()), p.lstat()):
            raise Refusal("Workspace changed.")
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT or sha(data) != revision:
        raise Refusal("Workspace revision changed.")
    return data


def remove(root: Path, names: list[str]):
    # Only files created by FORGE. Never recursively remove unknown entries.
    paths = [checked(root, n) for n in names]
    folders = {d for p in paths for d in p.parents if d.is_relative_to(root)}
    for p in paths:
        p.unlink(missing_ok=True)
    for folder in sorted(folders, key=lambda p: len(p.parts), reverse=True):
        if folder.exists():
            folder.rmdir()


def snapshots(files: dict[str, bytes]) -> list[Snapshot]:
    return [Snapshot(path=name, sha256=sha(data)) for name, data in files.items()]


def check_inventory(root: Path, proposed: list[Snapshot]):
    expected = {
        "original",
        "replacement.json",
        *("work/" + item.path for item in proposed),
    }
    for name in expected.copy():
        expected.update(p.as_posix() for p in Path(name).parents if p != Path("."))
    for base, dirs, files in os.walk(root):
        for entry in [*dirs, *files]:
            child = Path(base) / entry
            name = child.relative_to(root).as_posix()
            if name not in expected or link(child):
                raise Refusal("Unexpected workspace entry.")
            expected.remove(name)
    if expected:
        raise Refusal("Incomplete workspace.")


def store_candidate(ctx: Context, p: Proposal, edit: Replacement, updated: bytes):
    path = p.target.path
    proposed = {**ctx.files, path: updated}
    raw = edit.model_dump_json().encode()
    entries = {
        "original": ctx.files[path],
        "replacement.json": raw,
        **{"work/" + k: v for k, v in proposed.items()},
    }
    p.handoff = JudgeInput(
        workspace=p.id,
        originals=snapshots(ctx.files),
        proposed=snapshots(proposed),
        failure=p.observed,
        evidence=p.evidence,
        tests=ctx.plan.tests,
        required_checks=[
            "Reproduce the same failure on the original.",
            p.regression,
            "Compare the candidate and a healthy control under unchanged tests.",
        ],
        acceptance=p.expected,
        integrity=[
            "Original hashes checked",
            "Unique replacement",
            "Declaration scope",
            "Syntax parsed",
            "Protected change checks",
            "Copy hashes checked",
        ],
    )
    with LOCK:
        root = directory(p.id, True)
        created = []
        try:
            for name, data in entries.items():
                dest = checked(root, name, True)
                with dest.open("xb") as f:
                    created.append(name)
                    f.write(data)
                read_copy(root, name, sha(data))
            check_inventory(root, p.handoff.proposed)
            check_live(ctx)
            p.available = True
            save(p, sha(raw))
        except BaseException:
            p.available = False
            p.handoff = None
            remove(root, created)
            raise


def view(key: str) -> CandidateView:
    with LOCK:
        p, edit_hash = get(key)
        h = p.handoff
        if not p.available or not h:
            raise Refusal("No isolated copy.")
        root = directory(key)
        check_inventory(root, h.proposed)
        original = read_copy(root, "original", p.target.revision)
        edit = Replacement.model_validate_json(
            read_copy(root, "replacement.json", edit_hash)
        )
        files = {}
        for item in h.proposed:
            path_ok(item.path, test=True)
            files[item.path] = read_copy(root, "work/" + item.path, item.sha256)
        new = files[p.target.path]
        files[p.target.path] = original
        if snapshots(files) != h.originals or validate(
            original, p.target, edit, Attempt()
        ) != (new, p.proposed_end):
            raise Refusal("The isolated copy does not match the approved scope.")
        try:
            base = registered(p.project)
            stale = any(source(base, k) != data for k, data in files.items())
            if p.run:
                reference = investigation(
                    Objective(
                        project=p.project,
                        category=p.category,
                        run=p.run,
                        investigation=p.investigation,
                        observed=p.observed,
                        expected=p.expected,
                        regression=p.regression,
                    )
                )
                stale = stale or reference != (
                    p.target.path,
                    p.target.symbol,
                    p.target.revision,
                    p.evidence,
                )
        except (OSError, ValueError, ImportError):
            stale = True
        return CandidateView(
            proposal=p,
            replacement=edit,
            diff=changes(original, new, p.target.path),
            stale=stale,
            original=block(original, p.target.start, p.target.end),
            proposed=block(new, p.target.start, p.proposed_end),
        )


def update(key: str, reason: str = "") -> Proposal:
    with LOCK:
        p, edit_hash = get(key)
        if reason:
            if p.state == "Rejected":
                raise Refusal("Already rejected.")
            p.state = "Rejected"
            p.reason = reason
        elif p.available and p.handoff:
            root = directory(key)
            names = ["original", "replacement.json"]
            for item in p.handoff.proposed:
                path_ok(item.path, test=True)
                names.append("work/" + item.path)
            remove(root, names)
            p.available = False
            if p.state != "Rejected":
                p.state = "Verification unavailable"
                p.reason = "Workspace deleted."
        if p.stages[-1] != p.state:
            p.stages.append(p.state)
        save(p, edit_hash)
        return p
