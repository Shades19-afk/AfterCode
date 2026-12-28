"""Opt-in structured inference. No tools, project text or model narrative cross this boundary."""

import asyncio
import json
import os
import re
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from time import monotonic
from typing import Any, Protocol
from urllib.parse import urlsplit

from ..bolt.models import digest
from .contracts import (
    Assignment,
    Connection,
    Evidence,
    Inference,
    Proposal,
    validate_proposal,
)

SLOT = threading.BoundedSemaphore(1)
CACHE: OrderedDict[str, tuple[float, Proposal]] = OrderedDict()
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")
MAX_BYTES = 512 * 1024


class Unavailable(Exception):
    """Messages are fixed locally. Never pass through endpoint errors."""


class Provider(Protocol):
    async def models(self) -> list[str]: ...
    async def generate(self, config: Inference, prompt: str, progress: dict) -> str: ...
    async def close(self) -> None: ...


def endpoint(config: Connection) -> str:
    if config.kind == "ollama":
        return "http://127.0.0.1:11434/api"
    if not config.external:
        raise Unavailable("External access requires explicit approval")
    url = os.getenv("AFTERCODE_AI_BASE_URL", "").rstrip("/")
    try:
        parsed = urlsplit(url)
        local = parsed.hostname in {"127.0.0.1", "localhost", "::1"}
        if (
            not parsed.hostname
            or parsed.username is not None
            or parsed.query
            or parsed.fragment
            or not re.fullmatch(r"/[a-zA-Z0-9._/-]*|", parsed.path)
            or "\\" in url
            or any(c.isspace() for c in url)
            or not (parsed.scheme == "https" or local and parsed.scheme == "http")
        ):
            raise ValueError
        _ = parsed.port
    except ValueError as exc:
        raise Unavailable(
            "Configure a trusted HTTPS base URL or loopback server"
        ) from exc
    return url


class HTTPProvider:
    schema = Proposal.model_json_schema()

    def __init__(self, config: Connection, transport: Any = None):
        try:
            import httpx
        except ImportError as exc:
            raise Unavailable(
                "Install requirements-ai.txt to enable inference"
            ) from exc
        self.local = config.kind == "ollama"
        self.base = endpoint(config)
        token = os.getenv("AFTERCODE_AI_KEY", "") if not self.local else ""
        self.client = httpx.AsyncClient(
            trust_env=False,
            follow_redirects=False,
            transport=transport,
            headers={"Authorization": "Bearer " + token} if token else {},
            timeout=120,
            limits=httpx.Limits(max_connections=1, max_keepalive_connections=1),
        )
        self.sizes: dict[str, int] = {}

    async def close(self):
        await self.client.aclose()

    @asynccontextmanager
    async def request(self, path: str, body: dict | None = None):
        import httpx

        try:
            async with self.client.stream(
                "POST" if body else "GET", self.base + path, json=body
            ) as response:
                if response.status_code != 200:
                    raise Unavailable("Provider rejected the request")
                yield response
        except (httpx.HTTPError, httpx.InvalidURL, UnicodeError) as exc:
            raise Unavailable(
                "Provider unavailable. Check service and endpoint."
            ) from exc

    async def data(self, path: str, body: dict | None = None) -> dict:
        raw = bytearray()
        async with self.request(path, body) as response:
            async for part in response.aiter_bytes():
                if len(raw) + len(part) > MAX_BYTES:
                    raise Unavailable("Response too large")
                raw.extend(part)
        obj = json.loads(raw)
        if not isinstance(obj, dict) or obj.get("error"):
            raise Unavailable("Malformed provider response")
        return obj

    async def models(self) -> list[str]:
        obj = await self.data("/tags" if self.local else "/models")
        rows = obj["models" if self.local else "data"]
        if not isinstance(rows, list):
            raise Unavailable("Model list unavailable")
        models = []
        for row in rows[:200]:
            name = row.get("name" if self.local else "id")
            if not isinstance(name, str) or not MODEL.fullmatch(name):
                continue
            if self.local:
                if (
                    row.get("remote_host")
                    or row.get("remote_model")
                    or name.endswith(("-cloud", ":cloud"))
                ):
                    continue
                self.sizes[name] = int(row.get("size", 0))
            models.append(name)
        return models

    async def generate(self, c: Inference, prompt: str, progress: dict) -> str:
        schema = self.schema
        body: dict[str, Any] = {
            "model": c.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": c.stream,
        }
        if self.local:
            if c.model not in await self.models():
                raise Unavailable("Choose an installed local model")
            size = self.sizes[c.model]
            if not 0 < size <= c.model_mib * 1048576:
                raise Unavailable("Model exceeds configured size or size unknown")
            meta = await self.data("/show", {"model": c.model})
            if meta.get("remote_host") or meta.get("remote_model"):
                raise Unavailable("Remote Ollama models are disabled")
            body.update(
                format=schema,
                think=False,
                options={
                    "temperature": 0,
                    "num_ctx": c.context,
                    "num_predict": c.output,
                },
            )
            path = "/chat"
        else:
            body.update(
                max_tokens=c.output,
                temperature=0,
                response_format={"type": "json_object"},
            )
            path = "/chat/completions"
            if c.stream:
                body["stream_options"] = {"include_usage": True}
        progress["calls"] = progress.get("calls", 0) + 1
        if not c.stream:
            obj = await self.data(path, body)
            return extract(obj, self.local, progress, False)
        output = []
        finished = False
        async with self.request(path, body) as response:
            size = 0
            buf = bytearray()
            async for chunk in response.aiter_bytes():
                size += len(chunk)
                if size > MAX_BYTES:
                    raise Unavailable("Stream limit reached")
                buf.extend(chunk)
                while b"\n" in buf:
                    line, _, buf = buf.partition(b"\n")
                    line = line.strip()
                    if not line or line.startswith(b":"):
                        continue
                    if not self.local:
                        if not line.startswith(b"data:"):
                            continue
                        line = line[5:].strip()
                        if line == b"[DONE]":
                            finished = True
                            break
                    obj = json.loads(line)
                    output.append(extract(obj, self.local, progress, True))
                    progress["chunks"] += 1
                    if self.local and obj.get("done") is True:
                        finished = True
                        break
                if finished:
                    break
        if not finished:
            raise Unavailable("Stream interrupted")
        return "".join(output)


def extract(obj: dict, local: bool, progress: dict, stream: bool) -> str:
    if not isinstance(obj, dict) or obj.get("error"):
        raise Unavailable("Provider returned an error")
    if local:
        message = obj.get("message", {})
        if obj.get("done_reason") == "length" or (
            not stream and obj.get("done") is not True
        ):
            raise Unavailable("Incomplete generation")
        usage = obj
    else:
        choices = obj["choices"]
        if not choices and not obj.get("usage"):
            raise Unavailable("Empty provider response")
        if len(choices) > 1 or (
            choices and choices[0].get("finish_reason") not in (None, "stop")
        ):
            raise Unavailable("Unexpected completion")
        message = choices[0]["delta" if stream else "message"] if choices else {}
        usage = obj.get("usage") or {}
    for key, src in [
        ("input_tokens", "prompt_eval_count" if local else "prompt_tokens"),
        ("output_tokens", "eval_count" if local else "completion_tokens"),
    ]:
        if src in usage:
            value = usage[src]
            if type(value) is not int or value < 0:
                raise Unavailable("Invalid usage")
            progress[key] = value
    if message.get("tool_calls") or message.get("function_call"):
        raise Unavailable("Tool calls are forbidden")
    value = message.get("content", "")
    if not isinstance(value, str):
        raise Unavailable("Unexpected response content")
    return value


def instructions(tasks: list[Assignment], records: list[Evidence], budget: int) -> str:
    # Only typed identifiers, counts and fixed labels. Never send a finding's prose.
    choices = [
        {
            "id": t.id,
            "capability": t.capability,
            "approval": t.approval,
            "dependencies": t.dependencies,
            "max_seconds": t.timeout,
        }
        for t in tasks
    ]
    refs = [(r.id, r.source, r.type, r.reliability) for r in records]
    return (
        "Return JSON only. Prioritize the most useful investigation from the available tasks. "
        "Choose one or two distinct tasks. Copy id, capability, approval and dependencies exactly. "
        "Set objective to investigate, expected_output to observations, completion to record_evidence. "
        "evidence is an array of relevant reference IDs. seconds must be a positive integer within max_seconds. "
        'Format {"tasks":[{"id":"...","capability":"...","objective":"investigate","evidence":["e1"],'
        '"expected_output":"observations","dependencies":[],"seconds":5,"approval":"scope","completion":"record_evidence"}]}. '
        f"Combined seconds at most {budget}. Options and evidence (id,source,type,reliability) follow. "
        + json.dumps([choices, refs], separators=(",", ":"))
    )


@asynccontextmanager
async def slot():
    while not SLOT.acquire(blocking=False):
        await asyncio.sleep(0.05)
    try:
        yield
    finally:
        SLOT.release()


async def propose(
    c: Inference,
    tasks: list[Assignment],
    records: list[Evidence],
    budget: int,
    progress: dict,
    provider: Provider | None = None,
) -> Proposal:
    chosen = [t for t in tasks if t.state == "queued"]
    if not chosen:
        raise Unavailable("No eligible investigations")
    records = records[:12]
    prompt = instructions(chosen, records, budget)
    if len(prompt.encode()) + c.output + 128 > c.context:
        raise Unavailable("Increase context or reduce the selection")
    refs = {r.id for r in records}
    async with asyncio.timeout(c.timeout), slot():
        key = digest([c.model, c.context, c.output, c.model_mib, prompt])
        cached = CACHE.get(key)
        use_cache = c.cache and c.kind == "ollama" and provider is None
        if use_cache and cached and monotonic() - cached[0] < 300:
            validate_proposal(cached[1], tasks, refs, budget)
            progress.update(cached=True)
            return cached[1].model_copy(deep=True)
        client = provider or HTTPProvider(c)
        try:
            for attempt in range(c.retries + 1):
                progress.update(attempts=attempt + 1, chunks=0)
                try:
                    raw = await client.generate(c, prompt, progress)
                    break
                except Unavailable:
                    if attempt == c.retries or progress["chunks"]:
                        raise
                    await asyncio.sleep(0.2)
            if (
                progress.get("output_tokens", 0) > c.output
                or progress.get("input_tokens", 0) + progress.get("output_tokens", 0)
                > c.context
            ):
                raise Unavailable("Inference budget exceeded")
            result = Proposal.model_validate_json(raw)
            validate_proposal(result, tasks, refs, budget)
            if use_cache:
                CACHE[key] = (monotonic(), result.model_copy(deep=True))
                if len(CACHE) > 16:
                    CACHE.popitem(last=False)
            return result
        finally:
            await client.close()
