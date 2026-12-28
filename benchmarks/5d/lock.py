"""Verify exact source membership and LF-normalized content. Never refresh on measurement."""

import json
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))


def hashes(files):
    return {
        p.relative_to(ROOT).as_posix(): sha256(
            p.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for p in sorted(files)
    }


def engines():
    base = ROOT / "aftercode"
    files = [
        p
        for d in (
            base,
            base / "scout",
            base / "tesla",
            base / "pixel",
            base / "pixel/vendor",
            base / "bolt",
            base / "audit",
        )
        for p in d.iterdir()
        if p.suffix in {".py", ".js"}
    ]
    return hashes(
        files + [ROOT / "requirements.txt", ROOT / "benchmarks/requirements.txt"]
    )


def design():
    return hashes(
        [
            HERE / p
            for p in [
                "lock.py",
                "apps.py",
                "contracts.py",
                "oracle.py",
                "run.py",
                "score.py",
                "protocol.md",
            ]
        ]
    )


def check(name, actual, create=False):
    target = HERE / (name + ".json")
    if create:
        with target.open("x", encoding="utf8") as f:
            json.dump(actual, f, indent=2)
            f.write("\n")
    if json.loads(target.read_text(encoding="utf8")) != actual:
        raise RuntimeError(
            name + " differs from the recorded baseline. Use a matching checkout."
        )
    print(name, len(actual), "verified", flush=True)


def verify():
    check("engines", engines())
    check("design", design())


if __name__ == "__main__":
    check("engines", engines(), "--seal-engines" in sys.argv)
    if "--seal-engines" not in sys.argv:
        check("design", design(), "--seal-design" in sys.argv)
