"""Guard all requests, including warm samples. Never persist response bodies or URLs."""

import asyncio
import re
from contextlib import suppress
from time import monotonic

from playwright.async_api import Error, Page, Route, WebSocketRoute

from ..scout.models import origin
from .models import Experiment, digest

Cache = dict[str, tuple[float, dict[str, str], bytes]]
MAX_BYTES = 16 * 1024 * 1024


class Traffic:
    def __init__(self, page: Page, spec: Experiment, cache: Cache, warm: bool):
        self.page = page
        self.spec = spec
        self.cache = cache
        self.warm = warm
        self.rows: list[dict] = []
        self.notes: set[str] = set()
        self.pending = 0
        self.size = 0
        self.start = monotonic()

    async def socket(self, ws: WebSocketRoute):
        self.notes.add("Blocked WebSocket")
        await ws.close()

    async def handle(self, route: Route):
        self.pending += 1
        try:
            await self.fetch(route)
        except (Error, ValueError, OverflowError, TimeoutError):
            self.notes.add("Request blocked, over budget or failed")
            with suppress(Error):
                await route.abort()
        finally:
            self.pending -= 1

    async def fetch(self, route: Route):
        req = route.request
        url = req.url
        if (
            self.notes
            or len(self.rows) >= 150
            or len(url) > 2048
            or req.method
            not in {"GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"}
            or origin(url) != origin(self.spec.url)
            or req.frame != self.page.main_frame
            or (req.is_navigation_request() and self.rows)
            or (not self.spec.scenario and req.method not in {"GET", "HEAD", "OPTIONS"})
        ):
            raise ValueError
        begin = monotonic()
        kind = req.resource_type
        row: dict = {
            "resource": kind + "-" + digest([req.method, url])[:10],
            "kind": kind,
            "start": round((begin - self.start) * 1000, 2),
            "cached": False,
            "method": req.method,
            "url": url,
        }
        self.rows.append(row)
        headers = await req.all_headers()
        eligible = (
            kind in {"image", "script", "font", "stylesheet"}
            and req.method == "GET"
            and not {"authorization", "cookie", "range"}.intersection(headers)
        )
        hit = self.cache.get(url) if eligible and self.warm else None
        if hit and hit[0] > begin:
            await route.fulfill(status=200, headers=hit[1], body=hit[2])
            row.update(cached=True, bytes=0, decoded=len(hit[2]), status=200)
        else:
            await asyncio.sleep(self.spec.latency_ms / 1000)
            response = await route.fetch(max_redirects=0, timeout=8000)
            try:
                h = response.headers
                if 300 <= response.status < 400:
                    raise ValueError
                data = await response.body()
                self.size += len(data)
                if self.size > MAX_BYTES:
                    raise ValueError
                encoded = (
                    int(h["content-length"])
                    if "content-length" in h
                    else (None if "content-encoding" in h else len(data))
                )
                if req.method == "HEAD" or response.status == 204:
                    encoded = 0
                if encoded is not None and not 0 <= encoded <= MAX_BYTES:
                    raise ValueError
                row.update(status=response.status, bytes=encoded, decoded=len(data))
                policy = h.get("cache-control", "").lower()
                ttl = re.fullmatch(r"public,\s*max-age=(\d{1,8})", policy)
                if (
                    eligible
                    and not self.warm
                    and self.spec.warm
                    and response.status == 200
                    and ttl
                    and not {
                        "vary",
                        "set-cookie",
                        "content-encoding",
                        "age",
                    }.intersection(h)
                ):
                    self.cache[url] = (begin + int(ttl[1]), h, data)
                await route.fulfill(response=response)
                if response.status >= 400:
                    self.notes.add("HTTP error")
            finally:
                await response.dispose()
        row["duration"] = round((monotonic() - begin) * 1000, 2)

    def evidence(self, probe: dict) -> list[dict]:
        resources = probe["resources"]
        for row in self.rows:
            url = row.pop("url")
            timed = next((r for r in resources if r["url"] == url), None)
            if timed:
                resources.remove(timed)
                row.update(
                    start=timed["start"],
                    duration=timed["duration"],
                    blocking=timed["blocking"],
                )
            elif row["kind"] == "document":
                row.update(start=0, duration=probe["responseEnd"])
            image = next((i for i in probe["images"] if i["url"] == url), None)
            if image:
                row.update({k: image[k] for k in ("natural", "width", "below")})
        return [row.copy() for row in self.rows]
