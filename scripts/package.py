"""Stage a small, explicit distribution outside the checkout. Never publish."""

import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
dest = Path(sys.argv[1]).resolve()
dest.mkdir(parents=True, exist_ok=True)
if not (root / "web/out/index.html").is_file():
    raise SystemExit("Build the dashboard first.")
with TemporaryDirectory() as temp:
    work = Path(temp)
    for item in [
        "web/out",
        "aftercode",
        "examples/tiny",
        "examples/scout",
        "benchmarks/evaluation/history.json",
        "benchmarks/evaluation/report.json",
        "requirements.txt",
        "requirements-ai.txt",
        "requirements-code.txt",
        "Start-AfterCode.cmd",
        "distribution/aftercode.cjs",
        "FINAL_EVALUATION.md",
        "DESIGN_SYSTEM.md",
        "REVISION_BACKLOG.md",
        "INSTALLATION.md",
        "THIRD_PARTY_NOTICES.md",
        "PRODUCT_LIMITATIONS.md",
        "PRIVACY.md",
        "SECURITY.md",
        "USER_GUIDE.md",
        "GETTING_STARTED.md",
        "TROUBLESHOOTING.md",
        "CHANGELOG.md",
        "RELEASE_CHECKLIST.md",
        "ARCHITECTURE.md",
        "web/package-lock.json",
    ]:
        src = root / item
        target = work / item
        target.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(
                src,
                target,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.db", ".env*"),
            )
        else:
            shutil.copyfile(src, target)
    # The website and long-form engine studies travel separately in source.
    (work / "README.md").write_text(
        "# AfterCode local preview\n\n"
        "Start with [installation](INSTALLATION.md) and [the sample](GETTING_STARTED.md). "
        "Read the [workspace guide](USER_GUIDE.md), [privacy notes](PRIVACY.md), "
        "[release notes](CHANGELOG.md) and [evaluation](FINAL_EVALUATION.md). "
        "The demo, source and research reports are supplied separately.\n",
        encoding="utf8",
    )
    # Include upstream license notices as legal text, never bundle dependency trees.
    notices = work / "notices"
    notices.mkdir()
    for name in (
        "next",
        "react",
        "react-dom",
        "lucide-react",
        "@fontsource-variable/geist",
        "@fontsource-variable/geist-mono",
    ):
        upstream = root / "web/node_modules" / name
        notice = next(upstream.glob("LICENSE*", case_sensitive=False))
        shutil.copyfile(notice, notices / (name.replace("/", "-") + ".txt"))
    shutil.copy(root / "distribution/package.json", work / "package.json")
    (work / "distribution/aftercode.cjs").chmod(0o755)
    shutil.make_archive(str(dest / "aftercode-local-preview"), "zip", work)
    subprocess.run(
        [
            "npm.cmd" if sys.platform == "win32" else "npm",
            "pack",
            "--ignore-scripts",
            "--pack-destination",
            str(dest),
            "--silent",
        ],
        cwd=work,
        check=True,
    )
