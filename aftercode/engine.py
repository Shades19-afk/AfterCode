"""Read-only project discovery and audit events. Never imports target code."""

import json
import re
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel


class Project(BaseModel):
    path: str
    framework: str
    manager: str


class Event(BaseModel):
    agent: str
    status: Literal["pass", "warn", "skip", "error"]
    check: str
    location: str
    detail: str
    action: str = ""
    at: str = ""


class Agent(Protocol):
    def inspect(self, root: Path) -> Iterator[Event]: ...


def root_for(path: str) -> Path:
    if not path.strip() or path.strip().startswith(("//", "\\\\")):
        raise ValueError("Select a local directory.")
    root = Path(path.strip()).expanduser().resolve()
    if not root.is_dir() or root == root.parent:
        raise ValueError("Choose an existing project folder on this computer.")
    return root


locks = {
    "package-lock.json": "npm",
    "pnpm-lock.yaml": "pnpm",
    "yarn.lock": "yarn",
    "bun.lock": "bun",
    "bun.lockb": "bun",
}


def manifest(root: Path) -> dict:
    file = root / "package.json"
    if file.is_symlink() or file.stat().st_size > 512000:
        raise ValueError()
    data = json.loads(file.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or any(
        not isinstance(data.get(k, {}), dict)
        for k in ("scripts", "dependencies", "devDependencies")
    ):
        raise ValueError()
    return data


def discover(path: str) -> Project:
    root = root_for(path)
    framework = manager = "Unknown"
    if (root / "package.json").exists():
        try:
            data = manifest(root)
        except (ValueError, OSError, RecursionError):
            data = {}
        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        framework = next(
            (
                v
                for k, v in [
                    ("next", "Next.js"),
                    ("react", "React"),
                    ("vue", "Vue"),
                    ("express", "Express"),
                ]
                if k in deps
            ),
            "Node.js",
        )
        managers = {m for f, m in locks.items() if (root / f).is_file()}
        declared = str(data.get("packageManager", "")).split("@")[0]
        if declared in locks.values():
            managers.add(declared)
        manager = (
            "Conflict" if len(managers) > 1 else next(iter(managers), "Undeclared")
        )
    elif any(
        (root / f).is_file() for f in ("pyproject.toml", "requirements.txt", "uv.lock")
    ):
        framework = "Python"
        manager = (
            "uv"
            if (root / "uv.lock").exists()
            else "pip"
            if (root / "requirements.txt").exists()
            else "Undeclared"
        )
    return Project(path=str(root), framework=framework, manager=manager)


class Atlas:
    def inspect(self, root: Path) -> Iterator[Event]:
        p = discover(str(root))
        yield Event(
            agent="Atlas",
            status="pass" if p.framework != "Unknown" else "skip",
            check="Project discovery",
            location=".",
            detail=f"{p.framework} · {p.manager}",
        )
        if (root / "package.json").exists():
            try:
                data = manifest(root)
            except (ValueError, OSError, RecursionError):
                yield Event(
                    agent="Atlas",
                    status="error",
                    check="Manifest unreadable",
                    location="package.json",
                    detail="Expected a regular JSON object under 500 KB with valid dependency and script maps.",
                    action="Check JSON syntax and field types.",
                )
                return
            found = [f for f in locks if (root / f).is_file()]
            ok = bool(found) and p.manager != "Conflict"
            yield Event(
                agent="Atlas",
                status="pass" if ok else "warn",
                check="Dependency lock",
                location=", ".join(found) or "package.json",
                detail="Lock matches detected manager."
                if ok
                else "Conflicting package managers."
                if found
                else "No supported lockfile here.",
                action=""
                if ok
                else "Check the workspace root and keep one package manager consistent with CI.",
            )
            for task in ["build", "test"]:
                script = data.get("scripts", {}).get(task)
                ok = (
                    isinstance(script, str)
                    and bool(script.strip())
                    and "no test specified" not in script.lower()
                )
                yield Event(
                    agent="Atlas",
                    status="pass" if ok else "warn",
                    check=task.title() + " script",
                    location="package.json",
                    detail="Declared, execution not checked."
                    if ok
                    else "Missing or placeholder script.",
                    action=""
                    if ok
                    else f"Check workspace scripts or define scripts.{task} before enabling this CI step.",
                )


class Sherlock:
    def inspect(self, root: Path) -> Iterator[Event]:
        count = 0
        skipped = 0

        def unreadable(_: OSError) -> None:
            nonlocal skipped
            skipped += 1

        for path in sources(root, unreadable):
            if count >= 500:
                skipped += 1
                break
            try:
                if path.stat().st_size > 256000:
                    skipped += 1
                    continue
                lines = path.read_text(encoding="utf8").splitlines()
            except (ValueError, OSError):
                skipped += 1
                continue
            count += 1
            for i, line in enumerate(lines, 1):
                if re.search(
                    r"\b(TODO|FIXME)\b|throw new Error\([\x22\x27]Not implemented|raise NotImplementedError",
                    line,
                    re.IGNORECASE,
                ):
                    yield Event(
                        agent="Sherlock",
                        status="warn",
                        check="Possible unfinished work",
                        location=f"{path.relative_to(root).as_posix()}:{i}",
                        detail="A marker or unimplemented branch needs review.",
                        action="Check the referenced line against the requirement and add a regression test.",
                    )
                    break
        yield Event(
            agent="Sherlock",
            status="skip" if skipped or not count else "pass",
            check="Source inventory",
            location=".",
            detail=f"{count} source files read. "
            + (
                "Partial scan due to size, encoding or scan limits."
                if skipped
                else "Marker check only."
            ),
        )


def sources(
    root: Path, onerror: Callable[[OSError], None] | None = None
) -> Iterator[Path]:
    import os

    for base, dirs, files in os.walk(root, onerror=onerror):
        folder = Path(base)
        dirs[:] = sorted(
            d
            for d in dirs
            if not d.startswith(".")
            and d
            not in {
                "venv",
                "node_modules",
                "out",
                "dist",
                "coverage",
                "build",
                "__pycache__",
                "vendor",
                "target",
            }
            and not (folder / d).is_symlink()
            and not (folder / d).is_junction()
        )
        for name in sorted(files):
            file = folder / name
            if (
                not name.startswith(".")
                and file.suffix in {".js", ".jsx", ".ts", ".tsx", ".py", ".vue", ".mjs"}
                and not file.is_symlink()
                and file.is_file()
            ):
                yield file


def audit(path: str) -> Iterator[Event]:
    root = root_for(path)
    agents: list[Agent] = [Atlas(), Sherlock()]
    for agent in agents:
        for event in agent.inspect(root):
            event.at = datetime.now(UTC).isoformat()
            yield event
