import argparse
import asyncio
import sys
from pathlib import Path

from pydantic import ValidationError


def configure(sub) -> None:
    cmd = sub.add_parser("test", help="Run a local SCOUT browser test")
    cmd.add_argument("--url", help="Baseline target or explicit scenario URL override")
    cmd.add_argument("--scenario", type=Path)
    cmd.add_argument("--viewport", choices=["both", "desktop", "tablet", "mobile"])
    cmd.add_argument("--timeout-ms", type=int, default=5000)
    cmd.add_argument("--budget-s", type=int, default=90)
    for flag in ("json", "headed", "trace", "video"):
        cmd.add_argument("--" + flag, action="store_true")


def test(args: argparse.Namespace) -> int:
    from .models import Config, Scenario

    try:
        from .engine import Job

        scenario = None
        if args.scenario:
            if not args.scenario.is_file() or args.scenario.stat().st_size > 65536:
                raise ValueError("Use a scenario file up to 64 KiB")
            scenario = Scenario.model_validate_json(args.scenario.read_bytes())
            if args.url:
                scenario.url = args.url
        config = Config(
            url=args.url or (scenario.url if scenario else ""),
            scenario=scenario,
            viewport=args.viewport
            or (
                "mobile"
                if scenario and any(s.action == "tap" for s in scenario.steps)
                else "desktop"
                if scenario
                else "both"
            ),
            timeout_ms=args.timeout_ms,
            budget_s=args.budget_s,
            trace=args.trace,
            video=args.video,
            headed=args.headed,
        )
        report = asyncio.run(Job(config).execute())
    except (ValidationError, ValueError, OSError, ImportError):
        print(
            "Check the scenario, authorized URL and Playwright installation.",
            file=sys.stderr,
        )
        return 2
    if args.json:
        text = report.model_dump_json()
    else:
        rows = [
            f"SCOUT {report.id} | {report.status} | {report.duration_ms} ms {report.message}"
        ]
        rows.extend(
            f"{r.id} {r.status}: {r.expected} {r.locator} — {r.actual} {r.screenshot}"
            for r in report.steps
        )
        rows.extend(f"{e.step} {e.kind}: {e.message}" for e in report.events)
        text = "\n".join(rows)
    sys.stdout.buffer.write((text + "\n").encode("utf8"))
    return {"passed": 0, "failed": 1}.get(report.status, 2)
