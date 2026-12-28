"""Read local commit objects only. Never run checkout, status, filters or project commands."""

import os
import re
import shutil
import subprocess
from pathlib import Path
from time import monotonic

from .boundary import LIMIT, link
from .syntax import parse


def changes(root: Path, files: dict) -> dict:
    git = shutil.which("git")
    meta = root / ".git"
    if (
        not git
        or not meta.is_dir()
        or link(meta)
        or Path(git).resolve().is_relative_to(root)
    ):
        return {}
    # Decline linked Git storage or config redirects. Bound verification of metadata.
    start = monotonic()
    for name in ("objects", "objects/info", "objects/pack", "refs", "config", "HEAD"):
        p = meta / name
        if p.exists() and link(p):
            return {}
    if (meta / "objects/info/alternates").exists() or (meta / "commondir").exists():
        return {}
    try:
        config = meta / "config"
        if config.stat().st_size > 65536 or re.search(
            rb"(?im)^\s*\[\s*include", config.read_bytes()
        ):
            return {}
        checked = 0
        for base, dirs, names in os.walk(meta, followlinks=False):
            checked += len(dirs) + len(names)
            if (
                checked > 20000
                or monotonic() - start > 3
                or any(link(Path(base) / p) for p in [*dirs, *names])
            ):
                return {}
    except OSError:
        return {}
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
    }
    env.update(
        GIT_DIR=str(meta),
        GIT_WORK_TREE=str(root),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_NO_LAZY_FETCH="1",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_LITERAL_PATHSPECS="1",
        GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="",
    )

    def run(*args: str) -> bytes:
        return subprocess.run(
            [
                git,
                "--no-optional-locks",
                "--no-pager",
                "-c",
                "core.fsmonitor=false",
                "-c",
                "core.hooksPath=" + os.devnull,
                "-c",
                "log.showSignature=false",
                *args,
            ],
            cwd=root,
            env=env,
            stdin=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            timeout=4,
            check=True,
        ).stdout

    try:
        listing = run("ls-tree", "-rz", "HEAD")
        blobs = {}
        for line in listing.split(b"\0"):
            fields, _, path = line.partition(b"\t")
            if fields.startswith(b"100"):
                blobs[path.decode("utf8", "replace")] = fields.split()[-1].decode()
        raw = run(
            "log",
            "-8",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            "--format=%x00%H %ct",
            "--name-only",
            "-z",
        )
        history: list[dict] = []
        for token in raw.decode("utf8", "replace").split("\0"):
            token = token.strip()
            if re.fullmatch(r"[a-f0-9]{40,64} \d+", token):
                oid, at = token.split()
                history.append({"commit": oid[:12], "time": int(at), "paths": []})
            elif history and token in files:
                history[-1]["paths"].append(token)
        modified = {}
        for path, file in files.items():
            if monotonic() - start > 12:
                return {}
            if path not in blobs:
                modified[path] = [c["id"] for c in file["chunks"]]
            elif file["git_hash"] != blobs[path]:
                modified[path] = []
                if len(modified) > 32:
                    continue
                oid = blobs[path]
                if int(run("cat-file", "-s", oid)) > LIMIT:
                    continue
                try:
                    old = parse(path, run("cat-file", "blob", oid))
                except (ValueError, SyntaxError, RecursionError):
                    continue
                hashes = {c["id"]: c["body_hash"] for c in old["chunks"]}
                modified[path] = [
                    c["id"]
                    for c in file["chunks"]
                    if hashes.get(c["id"]) != c["body_hash"]
                ]
        return {"history": [c for c in history if c["paths"]], "changes": modified}
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}
