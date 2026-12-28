"""Restore the exact v1 coordinator in a disposable tree. Do not edit the working tree."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from lock import HERE, ROOT, check, design, engines


def baseline(
    action: str, dest: Path = HERE / "replay", *, approve=False, repeat=False
) -> None:
    dest = dest.resolve()
    if action == "run" and not (approve and repeat):
        raise ValueError("Approve fixtures and the fresh repeat separately")
    if action != "verify" and (
        dest == HERE / "results" or HERE / "results" in dest.parents
    ):
        raise ValueError("Choose a new output directory outside published results")
    actual = engines()
    manifest = json.loads((HERE / "engines.json").read_text(encoding="utf8"))
    archived = {
        "aftercode/audit/engine.py": "coordinator-v1.py.txt",
        "aftercode/audit/routes.py": "routes-v1.py.txt",
    }
    if set(actual) != set(manifest) or any(
        actual[k] != manifest[k] for k in actual if k not in archived
    ):
        raise RuntimeError("Engine membership or detector content changed")
    design_files = design()
    check("design", design_files)
    with TemporaryDirectory() as directory:
        root = Path(directory)
        bench = root / "benchmarks/5d"
        for relative in [
            *actual,
            *design_files,
            "benchmarks/5d/engines.json",
            "benchmarks/5d/design.json",
        ]:
            src = HERE / archived[relative] if relative in archived else ROOT / relative
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)

        def execute(file, *args):
            subprocess.run(
                [sys.executable, str(bench / file), *args], cwd=root, check=True
            )

        execute("lock.py")
        if action == "run":
            execute(
                "run.py", "--approve-fixtures", "--approve-repeat", "--out", str(dest)
            )
        if action in {"run", "score"}:
            execute("score.py", str(dest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["verify", "run", "score"])
    parser.add_argument("--out", type=Path, default=HERE / "replay")
    parser.add_argument("--approve-fixtures", action="store_true")
    parser.add_argument("--approve-repeat", action="store_true")
    options = parser.parse_args()
    baseline(
        options.action,
        options.out,
        approve=options.approve_fixtures,
        repeat=options.approve_repeat,
    )
