"""Run only with explicit approval for the fixed disposable suite and its repeat."""

import argparse
import asyncio
import importlib.metadata
import json
import os
import platform
import sys
import tempfile
import threading
from contextlib import suppress
from pathlib import Path
from time import monotonic

import psutil
from apps import NAMES, host
from contracts import PLANS
from lock import HERE, verify
from playwright.async_api import async_playwright


def project(report):
    return [
        {
            "module": a["module"],
            "profile": a["profile"],
            "phase": a["phase"],
            "status": a["status"],
            "ms": a["duration"],
            "evidence": a["evidence"],
            "drafts": len(a.get("drafts", [])),
            "note": a["note"],
            "signals": [
                {
                    "code": i["code"],
                    "level": i["level"],
                    "detail": i["detail"],
                    "id": i["fingerprint"],
                }
                for i in a["findings"]
            ],
        }
        for a in report["areas"]
    ]


async def trial(spec):
    from aftercode.audit.engine import Run
    from aftercode.audit.models import Audit

    start = monotonic()
    job = Run(Audit.model_validate(spec))
    await job.execute()
    return {
        "status": job.report["status"],
        "ms": round((monotonic() - start) * 1000),
        "areas": project(job.report),
    }


def monitor(done, memory):
    root = psutil.Process()
    while not done.wait(0.125):
        rss = 0
        for p in [root, *root.children(recursive=True)]:
            with suppress(psutil.Error):
                rss += p.memory_info().rss
        memory.append(rss)


async def block(app, side, arm, attempt):
    start = monotonic()
    done = threading.Event()
    memory = []
    watcher = threading.Thread(target=monitor, args=(done, memory), daemon=True)
    watcher.start()
    jobs = {}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            os.environ["AFTERCODE_DB"] = str(root / "audit.db")
            os.environ["AFTERCODE_ARTIFACTS"] = str(root / "artifacts")
            with host(root / "target", app, side) as (url, log):
                if arm == "A":
                    jobs["0"] = await trial(
                        {
                            "mode": "Standard",
                            "directory": str(root / "target"),
                            "log": log,
                            "url": url,
                            "devices": ["desktop", "mobile"],
                            "repeat": True,
                            "budget_s": 90,
                        }
                    )
                else:
                    for n, (steps, rule) in PLANS[app].items():
                        jobs[str(n)] = await trial(
                            {
                                "modules": ["Nexus"] if rule else ["SCOUT"],
                                "scenario": {
                                    "url": url,
                                    "name": "Reviewed check",
                                    "steps": steps,
                                },
                                "url": url,
                                "rule": rule,
                                "repeat": True,
                                "approved": True,
                                "budget_s": 30,
                            }
                        )
    finally:
        done.set()
        watcher.join()
    return {
        "app": NAMES[app],
        "side": side,
        "arm": arm,
        "attempt": attempt,
        "jobs": jobs,
        "peak_mib": round(max(memory) / 1048576, 1) if memory else None,
        "ms": round((monotonic() - start) * 1000),
    }


async def main(dest):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            channel=None if Path(pw.chromium.executable_path).exists() else "chrome"
        )
        version = browser.version
        await browser.close()
    env = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "browser": version,
        "cpu": os.cpu_count(),
        "ram": psutil.virtual_memory().total,
        "packages": {
            p: importlib.metadata.version(p)
            for p in ["playwright", "pydantic", "fastapi", "Pillow", "psutil"]
        },
    }
    envfile = dest / "environment.json"
    if envfile.exists() and json.loads(envfile.read_text()) != env:
        raise RuntimeError("Different environment. Start a separate result directory.")
    envfile.write_text(json.dumps(env, indent=2) + "\n", encoding="utf8")
    for attempt in (1, 2):
        for arm in ("A", "B"):
            for app in range(4):
                for side in (0, 1):
                    path = dest / f"{arm}-{app}-{side}-{attempt}.json"
                    if path.exists():
                        continue
                    row = await block(app, side, arm, attempt)
                    path.with_suffix(".partial").write_text(
                        json.dumps(row, indent=1) + "\n", encoding="utf8"
                    )
                    path.with_suffix(".partial").replace(path)
                    print(
                        path.name,
                        row["ms"],
                        [v["status"] for v in row["jobs"].values()],
                        flush=True,
                    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--approve-fixtures", action="store_true", required=True)
    parser.add_argument("--approve-repeat", action="store_true", required=True)
    parser.add_argument("--out", type=Path, default=HERE / "replay")
    args = parser.parse_args()
    verify()
    args.out.mkdir(parents=True, exist_ok=True)
    if not (args.out / "oracle.json").exists():
        from oracle import verify_outcomes

        verify_outcomes(args.out / "oracle.json")
    results = json.loads((args.out / "oracle.json").read_text())
    if len(results) != 80 or any(r["observed"] != r["assigned"] for r in results):
        sys.exit("Check ground truth")
    asyncio.run(main(args.out))
    verify()
