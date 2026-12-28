"""Shared admission policy for discovery, retrieval, and opening a citation."""

import os
import re
import stat
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from ..ingest import SENSITIVE, TOKEN

LANG = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JSX",
    ".ts": "TypeScript",
    ".tsx": "TSX",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
}
SKIP = {
    "node_modules",
    "dependencies",
    "deps",
    "artifacts",
    "site-packages-cache",
    "storybook-static",
    "vendor",
    "dist",
    "out",
    "build",
    "coverage",
    "target",
    "generated",
    "bin",
    "obj",
    "env",
    "venv",
    "__pycache__",
    "__generated__",
    "caches",
    "cache",
    "bower_components",
    "site-packages",
}
PRIVATE = re.compile(
    r"(?i)secret|credential|password|passwd|private[-_]?key|api[-_]?key|service[-_]?account|(?:^|[._-])(?:env|token|authkey|generated|min|bundle|pem|key)(?:$|[._-])"
)
LIMIT = 256 * 1024


def sha(data: bytes) -> str:
    return sha256(data).hexdigest()


def plain(name: str) -> bool:
    return bool(
        name
        and not name.startswith(".")
        and name.casefold() not in SKIP
        and not PRIVATE.search(name)
        and not re.search(r"[:\\\x00-\x1f]", name)
    )


def link(path: Path) -> bool:
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def registered(project: int) -> Path:
    from ..audit.store import resolve

    saved = Path(resolve(project))
    if (
        not saved.is_absolute()
        or str(saved).startswith(("//", "\\\\"))
        or saved == saved.parent
        or saved.resolve(strict=True) != saved
        or not saved.is_dir()
        or any(
            p.lower()
            in SKIP | {".git", ".next", ".venv", ".cache", ".aws", ".ssh", ".aftercode"}
            for p in saved.parts
        )
    ):
        raise ValueError("Invalid registered root")
    return saved


@lru_cache(maxsize=64)
def rules(text: str):
    from pathspec import GitIgnoreSpec

    return GitIgnoreSpec.from_lines(text.splitlines())


def ignores(directory: Path):
    specs = []
    for name in (".gitignore", ".ignore", ".aftercodeignore"):
        p = directory / name
        try:
            if (
                link(p)
                or not p.is_file()
                or p.stat().st_nlink != 1
                or p.stat().st_size > 65536
            ):
                raise ValueError("Cannot safely read ignore rules")
            specs.append(rules(p.read_text(encoding="utf-8-sig")))
        except FileNotFoundError:
            continue
    return specs


def safe_file(root: Path, relative: str) -> Path:
    p = root
    parts = relative.split("/")
    if not all(plain(x) for x in parts) or len(parts) > 32 or len(relative) > 512:
        raise ValueError("Excluded path")
    for i, part in enumerate(parts):
        rest = "/".join(parts[i:])
        for spec in ignores(p):
            if spec.match_file(rest) or (
                i + 1 < len(parts) and spec.match_file(part + "/")
            ):
                raise ValueError("Ignored source")
        p = p / part
        if (
            link(p)
            or p.resolve(strict=True) != p
            or (i + 1 < len(parts) and (p / ".git").exists())
        ):
            raise ValueError("Linked path")
    info = p.stat()
    if (
        p.suffix.lower() not in LANG
        or p.name.endswith(".d.ts")
        or not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1
        or info.st_size > LIMIT
    ):
        raise ValueError("Unsupported source")
    return p


def read(root: Path, relative: str) -> bytes:
    p = safe_file(root, relative)
    with p.open("rb") as f:
        if not os.path.samestat(os.fstat(f.fileno()), p.lstat()):
            raise ValueError("Changed path")
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT or b"\x00" in data:
        raise ValueError("Unsupported source")
    text = data.decode("utf-8")
    if (
        SENSITIVE.search(text)
        or TOKEN.search(text)
        or re.search(
            r"(?i)-----BEGIN .*PRIVATE KEY|://[^\s/]+:[^\s/]+@|@generated|generated file|do not edit",
            text,
        )
        or any(len(x) > 6000 for x in text.splitlines())
    ):
        raise ValueError("Sensitive or generated source")
    return data


def walk(root: Path):
    entries = 0
    for count, (directory, dirs, files) in enumerate(
        os.walk(
            root,
            followlinks=False,
            onerror=lambda _: (_ for _ in ()).throw(ValueError("Unreadable folder")),
        ),
        1,
    ):
        base = Path(directory)
        entries += len(dirs) + len(files)
        if count > 5000 or entries > 60000:
            raise ValueError("Directory budget exceeded")
        if link(base) or base.resolve(strict=True) != base:
            raise ValueError("Linked folder")
        specs = [
            (d, ignores(d)) for d in [base, *base.parents] if d.is_relative_to(root)
        ]

        def allowed(d, base=base, specs=specs):
            p = base / d
            return (
                plain(d)
                and not link(p)
                and not (p / ".git").exists()
                and not any(
                    spec.match_file(p.relative_to(parent).as_posix() + "/")
                    for parent, group in specs
                    for spec in group
                )
            )

        dirs[:] = sorted(
            d for d in dirs if allowed(d) and len(base.relative_to(root).parts) < 31
        )
        for name in sorted(files):
            if plain(name) and Path(name).suffix.lower() in LANG:
                yield (base / name).relative_to(root).as_posix()
