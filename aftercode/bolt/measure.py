"""Convert bounded browser observations into laboratory metrics."""

import asyncio
from contextlib import suppress
from pathlib import Path
from typing import Annotated

from playwright.async_api import Browser, CDPSession, Error, Page
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from ..scout.checks import perform
from ..scout.models import SIZES, Config, origin
from .models import Experiment
from .network import Cache, Traffic

PROBE = Path(__file__).with_name("probe.js").read_text(encoding="utf-8-sig")
Num = Annotated[float, Field(ge=0, le=1e14, allow_inf_nan=False)]
CLOCK = TypeAdapter(Num)
Point = Annotated[list[Num], Field(min_length=2, max_length=2)]
Series = Annotated[list[Point], Field(max_length=200)]


class Resource(BaseModel):
    url: str = Field(max_length=2048)
    start: Num
    duration: Num
    blocking: bool


class Image(BaseModel):
    url: str = Field(max_length=2048)
    natural: Num
    width: Num
    below: bool


class Observation(BaseModel):
    model_config = ConfigDict(strict=True)
    time: Num
    truncated: bool
    frames: list[Point] = Field(max_length=1800)
    scrolls: list[Num] = Field(max_length=200)
    responseEnd: Num
    load: Num
    dom: Num
    ttfb: Num
    fcp: Num | None = None
    lcp: Num | None = None
    cls: Num | None = None
    shifts: Series | None = None
    tasks: Series | None = None
    events: Series | None = None
    loaf: Series | None = None
    animations: Num
    nodes: Num
    resources: list[Resource] = Field(max_length=150)
    images: list[Image] = Field(max_length=150)


def drops(gaps: list[float]) -> int:
    return sum(max(0, round(gap * 60 / 1000) - 1) for gap in gaps)


def metrics(data: dict, rows: list[dict], steps: list[dict], cdp: dict) -> dict:
    m = {
        k: data[k]
        for k in ("load", "dom", "ttfb", "fcp", "lcp", "cls", "nodes", "animations")
        if data[k] is not None
    }
    m["requests"] = len(rows)
    m["hits"] = sum(r["cached"] for r in rows)
    for key, subset in (
        ("transfer", rows),
        ("javascript", [r for r in rows if r["kind"] == "script"]),
    ):
        if all(r["bytes"] is not None for r in subset):
            m[key] = sum(r["bytes"] for r in subset)
    responses = [r["duration"] for r in rows if r["kind"] in {"fetch", "xhr"}]
    if responses:
        m["api"] = max(responses)
    if data["tasks"] is not None:
        m["tasks"] = len(data["tasks"])
        m["longest"] = max((t[1] for t in data["tasks"]), default=0)
    if data["events"]:
        m["event"] = max(e[1] for e in data["events"])
    latency = [s["latency"] for s in steps if "latency" in s]
    if latency:
        m["interaction"] = max(latency)
    for key, source in (
        ("script", "ScriptDuration"),
        ("cpu", "TaskDuration"),
        ("layout", "LayoutDuration"),
        ("heap", "JSHeapUsedSize"),
    ):
        if source in cdp:
            m[key] = cdp[source] * (1 if key == "heap" else 1000)
    frames = sorted(t[1] for t in data["frames"])
    if len(frames) >= 5:
        m["frame95"] = frames[int((len(frames) - 1) * 0.95)]
        m["dropped"] = drops(frames)
    scroll = [
        gap
        for start, gap in data["frames"]
        if any(start <= t + 150 and start + gap >= t - 16 for t in data["scrolls"])
    ]
    if scroll and any(s["action"] == "scroll" for s in steps):
        m["scrollDrops"] = drops(scroll)
        m["smooth"] = 100 * sum(g <= 25 for g in scroll) / len(scroll)
    return {k: round(v, 5) for k, v in m.items()}


async def counters(session: CDPSession | None) -> dict:
    if session:
        with suppress(Error):
            raw = await session.send("Performance.getMetrics")
            return {r["name"]: r["value"] for r in raw["metrics"]}
    return {}


async def workflow(
    page: Page,
    spec: Experiment,
    session: CDPSession | None,
    traffic: Traffic,
    sample: dict,
):
    if not spec.scenario:
        return
    config = Config(url=spec.url, scenario=spec.scenario)
    signals: dict[str, object] = {"document": sample["http"]}
    for cycle in range(spec.cycles):
        for index, step in enumerate(spec.scenario.steps, 1):
            if traffic.notes or origin(page.url) != origin(spec.url):
                raise ValueError
            action = step.action
            start = CLOCK.validate_python(
                await page.evaluate("performance.now()"), strict=True
            )
            record: dict = {
                "cycle": cycle + 1,
                "step": index,
                "action": action,
                "start": start,
                "status": "inconclusive",
            }
            sample["steps"].append(record)
            try:
                async with asyncio.timeout(
                    (step.timeout_ms or config.timeout_ms) / 1000 + 0.5
                ):
                    await perform(page, step, config, signals)
                    if action != "wait" and not action.startswith("assert"):
                        end = await page.evaluate(
                            "new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(performance.now()))))"
                        )
                        end = CLOCK.validate_python(end, strict=True)
                        if end < start:
                            raise ValueError
                        record["latency"] = round(end - start, 2)
                    if action == "scroll":
                        await asyncio.sleep(0.24)
                record["status"] = "completed"
            except AssertionError:
                record["status"] = "failed"
                raise
        await asyncio.sleep(0.08)
        values = await counters(session)
        if "JSHeapUsedSize" in values:
            sample["heaps"].append(values["JSHeapUsedSize"])


async def measure(
    browser: Browser,
    spec: Experiment,
    device: str,
    cache: Cache,
    warm: bool,
    sample: dict,
):
    w, h = SIZES[device]
    ctx = await browser.new_context(
        viewport={"width": w, "height": h},
        has_touch=device == "mobile",
        is_mobile=device == "mobile",
        accept_downloads=False,
        service_workers="block",
    )
    try:
        page = await ctx.new_page()
        traffic = Traffic(page, spec, cache, warm)
        page.on("pageerror", lambda _: traffic.notes.add("Page script exception"))
        ctx.on("page", lambda _: traffic.notes.add("Unexpected page"))
        page.on("crash", lambda _: traffic.notes.add("Renderer crashed"))
        await ctx.route("**/*", traffic.handle)
        await ctx.route_web_socket("**/*", traffic.socket)
        await page.add_init_script(script=PROBE)
        session: CDPSession | None = None
        with suppress(Error):
            channel = await ctx.new_cdp_session(page)
            await channel.send("Performance.enable")
            session = channel
        if spec.cpu != 1:
            if not session:
                raise ValueError
            await session.send("Emulation.setCPUThrottlingRate", {"rate": spec.cpu})
        try:
            response = await page.goto(spec.url, wait_until="load", timeout=12000)
            if not response or not response.ok:
                raise ValueError
            sample["http"] = response.status
            await asyncio.sleep(0.55)
            initial = await page.evaluate("performance.timeOrigin")
            await workflow(page, spec, session, traffic, sample)
            for _ in range(25):
                if not traffic.pending:
                    break
                await asyncio.sleep(0.1)
            await asyncio.sleep(0.12)
            cdp = await counters(session)
            data = Observation.model_validate(
                await page.evaluate("window.__aftercodeLab()"), strict=True
            ).model_dump()
            if (
                traffic.pending
                or traffic.notes
                or data["truncated"]
                or not data["load"]
                or data["time"] != initial
                or origin(page.url) != origin(spec.url)
            ):
                raise ValueError
            rows = traffic.evidence(data)
            sample.update(
                network=rows,
                metrics=metrics(data, rows, sample["steps"], cdp),
                timeline={
                    k: data[k]
                    for k in ("frames", "scrolls", "tasks", "events", "shifts", "loaf")
                },
            )
            sample["unsupported"] = [
                k for k in ("tasks", "events", "shifts", "loaf") if data[k] is None
            ]
            if not cdp:
                sample["unsupported"].append("CDP counters")
            if warm and not sample["metrics"]["hits"]:
                sample["notes"].append(
                    "No eligible warm hits. Cache effect unverified."
                )
        finally:
            sample["notes"].extend(sorted(traffic.notes))
    finally:
        await ctx.close()
