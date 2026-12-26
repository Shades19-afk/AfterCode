"""Automatic pass. Approval policy uses profile and action types only."""

import asyncio
import tempfile
from concurrent.futures import ThreadPoolExecutor
from typing import get_args

from aftercode.scout import store
from aftercode.scout.models import Report
from aftercode.tesla.planner import Approval, Profile
from aftercode.tesla.runtime import Campaign, Selection, Settings

from .common import OUT, measure, record, target, write
from .server import APPS


def eligible(c):
    return not c.review and (
        c.profile == "normal"
        or c.kind in {"dialog", "mobile_menu", "required", "invalid", "short_input"}
    )


async def exercise(app: str, variant: str):
    with target(app, variant) as url:
        x = Campaign(
            Settings(
                url=url,
                max_pages=1,
                max_interactions=200,
                budget_s=300,
                profiles=list(get_args(Profile)),
                timeout_ms=2400,
                attempts=1,
            )
        )
        await x.execute()
        if not x.pages:
            raise RuntimeError((app, x.notice, x.baselines))
        cases = list(x.cases)
        plans = [
            {
                "id": c.id,
                "kind": c.kind,
                "profile": c.profile,
                "review": c.review,
                "heuristic": c.heuristic,
                "steps": [
                    s.model_dump(exclude_defaults=True) for s in c.scenario.steps
                ],
            }
            for c in cases
        ]
        out = {
            "discovery_ms": x.elapsed,
            "baseline": record(
                Report.model_validate(store.read(x.baselines[0]["run"]))
            ),
            "plans": plans,
            "outcomes": {},
        }
        approved = [
            Approval(id=c.id, disposable=True, repeat=c.repeatable)
            for c in cases
            if eligible(c)
        ]
        x.prepare(Selection(approved=approved))
        await x.execute()
        for key, item in x.results.items():
            trials = []
            for attempt in item["attempts"]:
                trial = record(Report.model_validate(store.read(attempt["run"])))
                trials.append(
                    trial
                    | {
                        "classification": attempt["classification"],
                        "step": attempt["step"],
                    }
                )
            out["outcomes"][key] = trials
        out["stop"] = x.notice
        out["coverage"] = x.snapshot()["coverage"]
        write(OUT / f"auto-{app}-{variant}.json", out)
        print(
            app,
            variant,
            len(cases),
            len(approved),
            len(x.results),
            x.notice,
            flush=True,
        )


def run_pair(app):
    for variant in ("a", "b"):
        asyncio.run(exercise(app, variant))


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as folder,
        measure("automatic", folder),
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        # Bootstrap the shared schema before launching two isolated app workers.
        store.history()
        list(pool.map(run_pair, APPS))
