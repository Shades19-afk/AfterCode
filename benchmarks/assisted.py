"""Isolated downstream assertions on recorded plans. No TESLA requests or rule changes."""

import asyncio
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor

from aftercode.scout import store
from aftercode.scout.engine import Job
from aftercode.scout.models import Config, Scenario, Step

from .common import OUT, measure, record, target, write
from .rubric import MATRIX, match
from .server import APPS


def augment(app, index, case, expected):
    steps = [Step.model_validate(s) for s in case["steps"]]
    if case["heuristic"] and steps[-1].action == "assert_page":
        steps.pop()
    if expected == "@checked":
        steps.extend([Step(action="refresh"), steps[-1]])
    elif case["kind"] == "filter_reset":
        steps.insert(2, Step(action="assert_text", value=expected))
    else:
        steps.append(Step(action="assert_text", value=expected))
    if (app, index) == ("tasks", 1):
        marker = next(s.value for s in steps if s.action == "fill")
        steps.insert(0, Step(action="assert_absent", value=marker))
        steps.extend([Step(action="refresh"), Step(action="assert_text", value=marker)])
    return steps


async def exercise(app, variant):
    data = json.loads((OUT / f"auto-{app}-{variant}.json").read_text())
    outcomes = {}
    with target(app, variant) as url:
        for i, rule in enumerate(MATRIX[app], 1):
            case = match(rule, data["plans"])
            if not rule.expect or not case:
                continue
            steps = augment(app, i, case, rule.expect)
            scenario = Scenario(url=url, name=rule.title, steps=steps)
            trials = []
            for _ in range(2):
                job = Job(
                    Config(
                        url=url,
                        scenario=scenario,
                        timeout_ms=2400,
                        viewport="mobile" if case["profile"] == "mobile" else "desktop",
                    )
                )
                job.read_only = True
                r = await job.execute()
                failure = next((s for s in r.steps if s.status == "failed"), None)
                verdict = "verified" if r.status == "passed" else "insufficient"
                if (
                    r.status == "failed"
                    and failure
                    and failure.action in ("assert_text", "assert_state")
                    and failure.actual != "Ambiguous locator"
                    and not any(e.kind == "blocked" for e in r.events)
                ):
                    verdict = "confirmed"
                trials.append(
                    record(r)
                    | {"classification": verdict, "step": failure.id if failure else ""}
                )
                if verdict != "confirmed":
                    break
            outcomes[str(i)] = trials
        write(OUT / f"assisted-{app}-{variant}.json", outcomes)
        print(app, variant, len(outcomes), flush=True)


def run_pair(app):
    for variant in ("a", "b"):
        asyncio.run(exercise(app, variant))


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as folder,
        measure("assisted", folder),
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        store.history()
        list(pool.map(run_pair, APPS))
