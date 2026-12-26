import asyncio
import json
import re
import sqlite3
import threading
import uuid
import zipfile
from contextlib import suppress
from pathlib import Path
from time import monotonic
from urllib.parse import urljoin, urlsplit

from playwright.async_api import Browser, Error, Page, Route, async_playwright
from playwright.async_api import TimeoutError as PlaywrightTimeout

from ..ingest import clean
from . import store
from .checks import DOM, baseline, perform, plan
from .models import SIZES, Config, Event, Report, Result, now, origin


def safe_url(url: str) -> str:
    try:
        base = origin(url)
        path = urlsplit(url).path
        return base + re.sub(
            r"(?i)/(?:token|password|secret|reset|auth)/.*",
            "/[redacted]",
            clean(path[:256]),
        )
    except ValueError:
        return "Unavailable"


def trace_actions(source: Path, target: Path) -> None:
    """Allow only timing and action metadata, no raw resources or request events."""
    with (
        zipfile.ZipFile(source) as z,
        zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as out,
    ):
        events = []
        for line in z.read("trace.trace").splitlines():
            item = json.loads(line)
            if item.get("type") in {"context-options", "before", "after"}:
                safe = {
                    k: item[k]
                    for k in (
                        "type",
                        "version",
                        "browserName",
                        "origin",
                        "platform",
                        "wallTime",
                        "monotonicTime",
                        "contextId",
                        "pageId",
                        "startTime",
                        "endTime",
                        "callId",
                        "class",
                        "method",
                        "apiName",
                    )
                    if k in item
                }
                if item["type"] == "before":
                    safe["params"] = {}
                events.append(json.dumps(safe))
        out.writestr("trace.trace", "\n".join(events) + "\n")
        out.writestr("trace.network", b"")
    source.unlink()


class Job:
    def __init__(self, c: Config):
        self.r = Report(id=uuid.uuid4().hex, config=c, steps=plan(c))
        self.c = c
        self.root = store.directory(self.r.id)
        self.paused = threading.Event()
        self.stop = threading.Event()
        self.done = threading.Event()
        self.snapshot = self.r.model_dump_json()
        self.start = 0.0
        self.current = ""
        self.shots = 0
        self.preview: bytes = b""
        self.last_frame = 0.0
        self.can_cancel = False
        self.read_only = c.scenario is None

    def publish(self) -> None:
        if self.start:
            self.r.duration_ms = int((monotonic() - self.start) * 1000)
        self.snapshot = self.r.model_dump_json()

    def event(self, kind: str, message: str) -> None:
        if len(self.r.events) < 100:
            self.r.events.append(Event(step=self.current, kind=kind, message=message))
            self.publish()

    async def boundary(self) -> None:
        if self.stop.is_set():
            raise asyncio.CancelledError
        if self.paused.is_set():
            self.r.status = "paused"
            self.publish()
            while self.paused.is_set():
                await asyncio.sleep(0.1)
        self.r.status = "running"

    async def capture(self, page: Page, row: Result, save: bool = False) -> None:
        if not save and monotonic() - self.last_frame < 0.65:
            return
        try:
            data = await page.screenshot(
                type="jpeg",
                quality=65,
                scale="css",
                timeout=2500,
                mask=[
                    page.locator(
                        'input[type=password],input[autocomplete^="cc-"],[data-private]'
                    )
                ],
            )
            self.preview = data
            self.last_frame = monotonic()
            self.r.frame += 1
            if save:
                if self.shots >= self.c.max_screenshots:
                    self.event("runner", "Screenshot budget exhausted")
                    if row.action == "screenshot":
                        row.status = "inconclusive"
                        row.actual = "Screenshot budget exhausted"
                    return
                name = row.id + ".jpg"
                (self.root / name).write_bytes(data)
                row.screenshot = name
                self.r.artifacts.append(name)
                self.shots += 1
            self.publish()
        except Error:
            self.event("runner", "Screenshot unavailable")
            if row.action == "screenshot":
                row.status = "error"
                row.actual = "Screenshot unavailable"

    async def observe(self, page: Page) -> None:
        """Optional read-only inspection after the initial load."""

    async def viewport(self, browser: Browser, size: str) -> None:
        c = self.c
        width, height = SIZES[size]
        ctx = await browser.new_context(
            has_touch=size == "mobile",
            viewport={"width": width, "height": height},
            accept_downloads=False,
            service_workers="block",
            record_video_dir=self.root if c.video else None,
        )
        base = origin(c.url)
        stats = {
            "exceptions": 0,
            "requests": 0,
            "blocked": 0,
            "blocked_images": 0,
            "pending": 0,
        }
        requests = 0
        page = await ctx.new_page()
        signals: dict[str, object] = {"latency": 0, "offline": False, "document": 0}
        crashed = False

        def crash(*args):
            nonlocal crashed
            crashed = True

        page.on("crash", crash)

        def exception(exc):
            stats["exceptions"] += 1
            self.event("exception", clean(str(exc).split("\n")[0][:4096])[:180])

        page.on("pageerror", exception)
        page.on(
            "console",
            lambda msg: (
                self.event(
                    "console " + msg.type, clean(msg.text.split("\n")[0][:4096])[:180]
                )
                if msg.type in {"warning", "error"}
                else None
            ),
        )

        def failure(url: str, status: str):
            stats["requests"] += 1
            self.event("network", status + " " + safe_url(url))

        async def guard(route: Route) -> None:
            nonlocal requests
            req = route.request
            requests += 1
            stats["pending"] += 1
            try:
                if (
                    origin(req.url) != base
                    or requests > 250
                    or (self.read_only and req.method not in {"HEAD", "GET", "OPTIONS"})
                    or (req.is_navigation_request() and req.frame != page.main_frame)
                ):
                    raise ValueError
                if signals["offline"]:
                    self.event("simulation", "Offline · request interrupted")
                    await route.abort("internetdisconnected")
                    return
                if signals["latency"]:
                    await asyncio.sleep(0.35)
                response = await route.fetch(max_redirects=0, timeout=c.timeout_ms)
                try:
                    if req.is_navigation_request():
                        signals["document"] = response.status
                    if (
                        300 <= response.status < 400
                        and "location" in response.headers
                        and origin(urljoin(req.url, response.headers["location"]))
                        != base
                    ):
                        raise ValueError
                    if response.status >= 400:
                        failure(req.url, f"HTTP {response.status}")
                    await route.fulfill(response=response)
                finally:
                    await response.dispose()
            except ValueError:
                stats["blocked"] += 1
                if req.resource_type == "image":
                    stats["blocked_images"] += 1
                self.event("blocked", "Origin, frame, method or request budget")
                with suppress(Error):
                    await route.abort()
            except Error:
                failure(req.url, "Request failed")
                with suppress(Error):
                    await route.abort()
            finally:
                stats["pending"] -= 1

        await ctx.route("**/*", guard)

        async def block_socket(ws):
            stats["blocked"] += 1
            self.event("blocked", "WebSocket blocked")
            await ws.close()

        await ctx.route_web_socket("**/*", block_socket)
        if c.trace:
            await ctx.tracing.start(snapshots=False, screenshots=False, sources=False)
        rows = [r for r in self.r.steps if r.viewport == size]
        self.can_cancel = True
        try:
            for i, row in enumerate(rows):
                await self.boundary()
                self.current = row.id
                row.status = "running"
                started = monotonic()
                self.publish()
                try:
                    if crashed or page.is_closed():
                        raise Error("Page lost")
                    if i == 0:
                        response = await page.goto(
                            c.url, timeout=c.timeout_ms, wait_until="load"
                        )
                        if not response:
                            raise Error("No document")
                        row.actual = f"HTTP {response.status}"
                        row.status = "failed" if response.status >= 400 else "passed"
                        await asyncio.sleep(0.35)
                        if row.status == "passed":
                            await self.observe(page)
                    elif c.scenario:
                        step = c.scenario.steps[i - 1]
                        async with asyncio.timeout(
                            (step.timeout_ms or c.timeout_ms) / 1000 + 0.3
                        ):
                            await perform(page, step, c, signals)
                        row.status = "passed"
                        row.actual = (
                            "Expectation met"
                            if step.action.startswith("assert")
                            else "Action completed"
                        )
                    else:
                        if i == 1:
                            stats.update(await page.evaluate(DOM))
                        baseline(row, stats)
                    if origin(page.url) != base:
                        raise ValueError
                except (PlaywrightTimeout, AssertionError, TimeoutError):
                    row.status = "failed" if i and not crashed else "error"
                    row.actual = {
                        "assert_page": "Expected page condition not observed",
                        "assert_absent": "Text already visible before the operation",
                        "load": "Document load timed out",
                        "assert_text": "Expected text was absent or not visible",
                        "assert_visible": "Target was absent or hidden",
                        "assert_url": "Current URL did not match the expected path",
                        "assert_state": "Target did not reach the expected state",
                    }.get(row.action, "Action timed out or navigation failed")
                except (ValueError, Error) as exc:
                    row.status = (
                        "failed" if "strict mode violation" in str(exc) else "error"
                    )
                    row.actual = (
                        "Ambiguous locator"
                        if row.status == "failed"
                        else "Page, browser or action unavailable. Check target and execution policy."
                    )
                row.at = now()
                row.url = safe_url(page.url)
                row.duration_ms = int((monotonic() - started) * 1000)
                await self.capture(
                    page,
                    row,
                    row.status in {"error", "failed", "warning"}
                    or row.action == "screenshot"
                    or i == len(rows) - 1,
                )
                self.publish()
                if row.status == "error" or (
                    row.status == "failed" and (not i or c.scenario)
                ):
                    for future in rows[i + 1 :]:
                        future.status = "skipped"
                    break
        finally:
            self.can_cancel = False
            if c.trace:
                raw = self.root / (size + ".tmp")
                name = size + ".zip"
                try:
                    await ctx.tracing.stop(path=raw)
                    trace_actions(raw, self.root / name)
                    self.r.artifacts.append(name)
                except (Error, OSError, KeyError, ValueError, zipfile.BadZipFile):
                    self.event("runner", "Trace unavailable")
                finally:
                    raw.unlink(missing_ok=True)
            await ctx.close()
            if c.video and page.video:
                name = size + ".webm"
                await page.video.save_as(self.root / name)
                await page.video.delete()
                self.r.artifacts.append(name)

    async def session(self) -> None:
        if self.stop.is_set():
            raise asyncio.CancelledError
        async with async_playwright() as pw:
            if self.stop.is_set():
                raise asyncio.CancelledError
            adapter = getattr(pw, self.c.browser)
            channel = (
                "chrome"
                if self.c.browser == "chromium"
                and not Path(adapter.executable_path).exists()
                else None
            )
            browser = await adapter.launch(
                headless=not self.c.headed, channel=channel, timeout=15000
            )
            try:
                for size in dict.fromkeys(r.viewport for r in self.r.steps):
                    if self.stop.is_set():
                        raise asyncio.CancelledError
                    await self.viewport(browser, size)
            finally:
                await browser.close()

    async def execute(self) -> Report:
        self.start = monotonic()
        self.r.status = "running"
        self.publish()
        timed_out = False
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            task = asyncio.create_task(self.session())
            try:
                while not task.done():
                    timed_out = monotonic() - self.start >= self.c.budget_s
                    if timed_out:
                        self.stop.set()
                    # Let the driver finish startup or close its pipes before stopping.
                    if self.stop.is_set() and self.can_cancel:
                        task.cancel()
                        break
                    await asyncio.wait([task], timeout=0.15)
                    self.publish()
                await task
                if self.stop.is_set():
                    raise asyncio.CancelledError
            finally:
                if not task.done():
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
            statuses = {s.status for s in self.r.steps}
            if "error" in statuses:
                self.r.status = "error"
            elif "failed" in statuses:
                self.r.status = "failed"
            elif statuses - {"passed", "warning"}:
                self.r.status = "inconclusive"
            else:
                self.r.status = "passed"
        except asyncio.CancelledError:
            self.r.status = "error" if timed_out else "cancelled"
            self.r.message = "Execution budget exceeded" if timed_out else "Stopped"
        except (Error, OSError, ValueError, RuntimeError, TimeoutError) as exc:
            self.r.status = "error"
            self.r.message = f"Browser execution unavailable ({type(exc).__name__}). Check browser installation, target and artifact storage."
        finally:
            for step in self.r.steps:
                if step.status in {"pending", "running"}:
                    step.status = (
                        "error"
                        if step.status == "running" and self.r.status == "error"
                        else "skipped"
                    )
                    step.at = now()
                    step.actual = self.r.message
            self.r.frame = 0
            self.publish()
            try:
                store.save(self.r)
            except (sqlite3.Error, OSError, ValueError):
                self.r.status = "error"
                self.r.message = "Could not persist report or apply retention"
            self.publish()
            self.done.set()
        return self.r
