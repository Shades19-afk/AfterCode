import asyncio
from time import monotonic
from typing import Any

from playwright.async_api import Browser, Error

from ..scout.engine import Job
from ..scout.models import SIZES, Config, Report, now, origin
from . import store
from .analysis import summarize
from .measure import measure
from .models import Experiment, digest
from .network import Cache


class Lab(Job):
    def __init__(self, spec: Experiment, limits: dict):
        super().__init__(Config(url=spec.url, viewport="desktop"))
        self.spec = spec
        self.completed = 0
        self.report: dict[str, Any] = {
            "id": self.r.id,
            "started": now(),
            "status": "Running",
            "groups": [],
            "target": origin(spec.url) + " / " + digest(spec.url)[:10],
            "kind": "Laboratory · Chromium · simulated static warm cache",
            "settings": spec.model_dump(exclude={"url", "scenario"}),
            "limits": limits,
            "actions": [s.action for s in spec.scenario.steps] if spec.scenario else [],
        }

    async def viewport(self, browser: Browser, size: str) -> None:
        spec = self.spec
        self.report["browser"] = browser.version
        for device in spec.devices:
            width, height = SIZES[device]
            flow = spec.scenario
            if flow and spec.cycles > 1:
                flow = flow.model_copy(update={"steps": flow.steps * spec.cycles})
            related = store.pixel(
                digest(
                    [spec.url, f"{width}x{height}", flow.model_dump() if flow else None]
                )
            )
            groups = []
            for mode in ["cold", "warm"] if spec.warm else ["cold"]:
                group: dict = {
                    "device": device,
                    "cache": mode,
                    "samples": [],
                    "pixel": related,
                    "signature": spec.signature(browser.version, device, mode),
                }
                groups.append(group)
                self.report["groups"].append(group)
            for _ in range(spec.samples):
                cache: Cache = {}
                for group in groups:
                    sample: dict = {
                        "steps": [],
                        "heaps": [],
                        "notes": [],
                        "status": "Inconclusive",
                    }
                    group["samples"].append(sample)
                    started = monotonic()
                    try:
                        await asyncio.wait_for(
                            measure(
                                browser,
                                spec,
                                device,
                                cache,
                                group["cache"] == "warm",
                                sample,
                            ),
                            25,
                        )
                        sample["status"] = "Measured"
                    except (
                        Error,
                        TimeoutError,
                        ValueError,
                        AssertionError,
                        OSError,
                    ) as exc:
                        sample["notes"].append(
                            f"{type(exc).__name__} during measurement. Check target, steps, CPU support and time limits."
                        )
                        return
                    finally:
                        sample["elapsed"] = round((monotonic() - started) * 1000)
                        self.completed += 1

    async def execute(self) -> Report:
        start = monotonic()
        report = self.report
        try:
            await asyncio.wait_for(self.session(), self.c.budget_s)
        except (Error, TimeoutError, ValueError, OSError, RuntimeError) as exc:
            report["error"] = (
                f"{type(exc).__name__} during lab session. Check browser availability and 90 s limit."
            )
        report["duration_ms"] = round((monotonic() - start) * 1000)
        for group in report["groups"]:
            summarize(group, report["limits"], self.spec.samples)
        complete = (
            self.completed == self.spec.count
            and "error" not in report
            and all(g["complete"] for g in report["groups"])
        )
        results = {b["result"] for g in report["groups"] for b in g["budgets"].values()}
        report["status"] = (
            "Incomplete"
            if not complete
            else "Budget exceeded"
            if "Violation" in results
            else "Unverified budget"
            if "Unverified" in results
            else "Measured"
        )
        self.r.status = (
            "failed"
            if "Violation" in results
            else "passed"
            if complete and results == {"Within"}
            else "inconclusive"
        )
        store.save(report)
        return self.r
