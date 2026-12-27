"""A matrix uses one SCOUT browser and one clean, guarded context per viewport."""

import asyncio
from pathlib import Path
from time import monotonic
from typing import Any, cast

from playwright.async_api import Browser, BrowserContext, Error, Page

from ..nexus import PROBE
from ..scout.checks import plan
from ..scout.engine import Job, safe_url
from ..scout.models import Config, Report, Result, now, origin
from . import store
from .images import compare
from .issues import AXE, finding
from .models import Audit, Device

ROOT = Path(__file__).parent
SCRIPT = (ROOT / "probe.js").read_text(encoding="utf8")


class SizedBrowser:
    def __init__(self, browser: Browser, device: Device):
        self.browser = browser
        self.device = device

    async def new_context(self, **options: Any) -> BrowserContext:
        options.update(
            viewport=self.device.model_dump(),
            has_touch=self.device.width <= 820,
            device_scale_factor=1,
        )
        return await self.browser.new_context(**options)


async def shot(page: Page) -> bytes:
    return await page.screenshot(
        type="png",
        scale="css",
        animations="disabled",
        caret="hide",
        timeout=5000,
        mask=[
            page.locator(
                'input[type=password],input[autocomplete^="cc-"],[data-private]'
            )
        ],
    )


async def inspect(page: Page, phase: str, **data: Any):
    return await page.evaluate(SCRIPT, dict(phase=phase, **data))


class Matrix(Job):
    def __init__(self, spec: Audit):
        self.spec = spec
        super().__init__(
            Config(url=spec.url, scenario=spec.workflow(), viewport="desktop")
        )
        self.frames: dict[tuple[str, str], bytes] = {}
        self.report: dict[str, Any] = {
            "id": self.r.id,
            "url": safe_url(spec.url),
            "started": now(),
            "status": "Queued",
            "views": [],
            "devices": [d.key for d in spec.devices],
            "settings": spec.model_dump(exclude={"scenario", "expected", "url"}),
            "actions": [s.action for s in self.c.scenario.steps]
            if self.c.scenario
            else [],
            "manual": [
                "Verify reading order, focus cues and keyboard escape paths.",
                "Review screen reader output, zoom, contrast over imagery and motion preferences.",
                "Exercise missing loading, empty and error states in disposable scenarios.",
            ],
        }
        self.view: dict[str, Any] = {}
        self.device = spec.devices[0]
        self.axe = (ROOT / "vendor/axe.min.js").read_text(encoding="utf8")

    async def execute(self) -> Report:
        self.start = monotonic()
        self.report["status"] = "Running"
        try:
            await asyncio.wait_for(self.session(), timeout=self.c.budget_s)
            views = self.report["views"]
            self.report["status"] = (
                "Incomplete"
                if any(v["status"] != "Complete" for v in views)
                else "Complete"
            )
        except (TimeoutError, Error, ValueError, OSError, RuntimeError) as exc:
            self.report.update(
                status="Incomplete",
                error=f"{type(exc).__name__} during capture. Check Chrome, target and 90 s budget.",
            )
        self.report["duration_ms"] = round((monotonic() - self.start) * 1000)
        self.r.duration_ms = self.report["duration_ms"]
        if self.report["status"] != "Complete":
            self.r.status = "inconclusive"
        elif any(
            i["classification"] == "Confirmed"
            for v in self.report["views"]
            for i in v["issues"]
        ):
            self.r.status = "failed"
        else:
            self.r.status = "passed"
        store.save(self.report, self.frames)
        return self.r

    async def viewport(self, browser: Browser, size: str) -> None:
        for device in self.spec.devices:
            self.device = device
            self.view = {
                "device": device.key,
                "scope": store.scope(self.spec, device),
                "status": "Incomplete",
                "notes": [],
                "manual": [],
                "issues": [],
                "states": [],
                "tabs": [],
                "baseline": None,
            }
            self.r.steps = plan(self.c)
            if self.read_only:
                self.r.steps = self.r.steps[:1]
            self.r.events.clear()
            try:
                await super().viewport(
                    cast(Browser, SizedBrowser(browser, device)), size
                )
            except (Error, ValueError, TimeoutError, OSError, KeyError) as exc:
                self.view["notes"].append(
                    f"Inspection interrupted ({type(exc).__name__})"
                )
            self.view["steps"] = [
                {"action": s.action, "status": s.status} for s in self.r.steps
            ]
            if any(e.kind == "blocked" for e in self.r.events):
                self.view["notes"].append(
                    "SCOUT blocked requests. Rendering may be incomplete."
                )
            if self.view["notes"]:
                self.view["status"] = "Incomplete"
            self.report["views"].append(self.view)

    async def capture(self, page: Page, row: Result, save: bool = False) -> None:
        if row.status != "passed":
            self.view["notes"].append(f"{row.action} • {row.actual}")
            return
        if row is not self.r.steps[-1]:
            return
        d, s, v = self.device, self.spec, self.view
        key = d.key
        if origin(page.url) != origin(s.url) or page.viewport_size != d.model_dump():
            raise ValueError("Target or viewport changed")
        await page.evaluate("""async () => {
          await Promise.race([document.fonts.ready,new Promise(resolve=>setTimeout(resolve,2500))]);
          await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))));
        }""")
        if not await page.evaluate("document.fonts.status==='loaded'"):
            v["notes"].append("Fonts did not settle")
        rows = await inspect(page, "shift")
        if rows:
            v["manual"].append("Movement observed before capture. Check repeatability.")
        current = await shot(page)
        self.frames[key, "current"] = current
        v["image"] = base = f"/api/pixel/{self.r.id}/{key}"
        layout = await inspect(page, "layout")
        v["states"] = layout["states"]
        rows.extend(layout["rows"])
        v["notes"].extend(layout["notes"])
        if s.target:
            actual = await page.evaluate(PROBE, {"name": s.target, "table": False})
            if actual is None:
                v["notes"].append("Expected text unavailable or ambiguous")
            elif actual != s.expected:
                rows.extend(await inspect(page, "contract", target=s.target))
        previous = store.latest(v["scope"])
        if previous:
            v["baseline"], before = previous
            v["diff"], heat, issue = compare(before, current, s)
            self.frames[key, "diff"] = heat
            if not v["diff"]["compared"]:
                v["notes"].append("No unmasked pixels")
            if issue:
                rows.insert(0, issue)
        try:
            await page.evaluate(self.axe)
            axe = await inspect(page, "axe", rules=list(AXE))
            v["manual"].extend(axe["review"])
            v["notes"].extend(axe["notes"])
            rows.extend(axe["rows"])
            v["axe"] = True
        except Error:
            v["notes"].append("Local axe checks unavailable")
        await page.emulate_media(reduced_motion="reduce")
        await asyncio.sleep(0.1)
        rows.extend(await inspect(page, "motion"))
        await page.emulate_media(reduced_motion="no-preference")
        for n in range(6):
            await page.keyboard.press("Tab")
            focus = await inspect(page, "focus")
            if not focus["focus"] or focus["focus"] in v["tabs"]:
                break
            v["tabs"].append(focus["focus"])
            if focus["rows"]:
                frame = f"tab{n}"
                self.frames[key, frame] = await shot(page)
                rows.extend(dict(r, frame=frame) for r in focus["rows"])
        if not v["tabs"]:
            v["manual"].append("No Tab stop observed. Check keyboard reachability.")
        if origin(page.url) != origin(s.url):
            raise ValueError("Navigation during inspection")
        v["issues"] = [finding(raw, s, d, i, base) for i, raw in enumerate(rows)]
        v["status"] = "Complete"
