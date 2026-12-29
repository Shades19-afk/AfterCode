"""Bounded provider adapters for existing ATLAS structured contracts."""

import asyncio
import json
import math
import os
from collections import OrderedDict
from time import monotonic
from typing import Any

from pydantic import BaseModel

from ..atlas.contracts import Connection, Inference, Proposal
from ..atlas.provider import HTTPProvider, Unavailable, endpoint, extract
from ..bolt.models import digest
from ..forge.models import Replacement
from ..intelligence.contracts import Picks
from ..watson.models import Ranking
from .config import (
    LOCK,
    URLS,
    Kind,
    Profile,
    Task,
    connections,
    handle,
    load,
    model_id,
    secret,
)
from .ledger import Attempt

SCHEMAS: dict[str, type[BaseModel]] = {
    "atlas": Proposal,
    "watson": Ranking,
    "forge": Replacement,
    "code": Picks,
}
CACHE: OrderedDict[str, tuple[float, str]] = OrderedDict()


class Transient(Unavailable):
    pass


def binding(task: Task, c: Inference) -> Profile:
    if not c.share or c.kind == "compatible" and not c.external:
        raise Unavailable("Review the data sharing scope.")
    if c.model.startswith("managed/"):
        p = load().choose(task)
        if (
            not p
            or c.model != handle(p, task)
            or p.external != (c.kind == "compatible")
        ):
            raise Unavailable("Model settings changed. Review again.")
        return p
    return Profile(
        provider=c.kind,
        model=c.model,
        context=c.context,
        output=c.output,
        timeout=c.timeout,
        model_mib=c.model_mib,
        retries=c.retries,
        cache=c.cache and c.kind == "ollama",
    )


def options(p: Profile) -> dict:
    return {"num_ctx": p.context, **({"num_gpu": 0} if p.device == "cpu" else {})}


def count(value: object) -> int | None:
    if value is None:
        return None
    if type(value) is not int or not 0 <= value < 2**31:
        raise Unavailable("Invalid usage data.")
    return value


class Transport(HTTPProvider):
    def __init__(self, kind: Kind, legacy: bool = False, transport: Any = None):
        self.kind = kind
        self.credential = ""
        base = URLS[kind]
        if kind != "ollama":
            if load().local_only:
                raise Unavailable("Local-only mode is active.")
            if legacy:
                base = endpoint(Connection(kind="compatible", external=True))
                self.credential = os.environ.get("AFTERCODE_AI_KEY", "")
            else:
                row = connections().get(kind)
                if not row:
                    raise Unavailable("Connect this provider first.")
                self.credential = secret(row)
                if kind == "compatible":
                    base = row["endpoint"]
        super().__init__(Connection(), transport)
        self.base = base
        self.local = kind == "ollama"
        if kind == "anthropic":
            self.client.headers.update(
                {"x-api-key": self.credential, "anthropic-version": "2023-06-01"}
            )
        elif self.credential:
            self.client.headers.update({"Authorization": "Bearer " + self.credential})

    async def fetch(self, path: str, body: dict | None = None) -> dict:
        import httpx

        raw = bytearray()
        try:
            async with self.client.stream(
                "POST" if body else "GET", self.base + path, json=body
            ) as response:
                status = response.status_code
                if status in (401, 403):
                    raise Unavailable("Credential invalid or access denied.")
                if status == 429:
                    raise Transient("Provider rate limited the request.")
                if status >= 500:
                    raise Transient("Provider service unavailable.")
                if status == 404:
                    raise Unavailable("Endpoint or model unavailable.")
                if status in (400, 413, 422):
                    raise Unavailable(
                        "Check model capabilities, context and generation parameters."
                    )
                if status != 200:
                    raise Unavailable("Provider rejected the request.")
                async for block in response.aiter_bytes():
                    limit = (
                        8 * 1024 * 1024
                        if path.startswith("/models") or path == "/embed"
                        else 512 * 1024
                    )
                    if len(raw) + len(block) > limit:
                        raise Unavailable("Response too large.")
                    raw.extend(block)
            data = json.loads(raw)
            if not isinstance(data, dict) or data.get("error"):
                raise ValueError
            return data
        except httpx.TimeoutException:
            raise Transient("Provider timeout.") from None
        except (httpx.HTTPError, httpx.InvalidURL, OSError):
            raise Transient("Provider network failure.") from None
        except (ValueError, RecursionError):
            raise Unavailable("Malformed response.") from None

    async def inspect_local(self, name: str) -> dict:
        meta = await self.fetch("/show", {"model": name})
        if meta.get("remote_host") or meta.get("remote_model"):
            raise Unavailable("Remote Ollama models are disabled.")
        caps = meta.get("capabilities", [])
        info = meta.get("model_info", {})
        if not isinstance(caps, list) or not isinstance(info, dict):
            raise Unavailable("Invalid model information.")
        return {
            "capabilities": [
                v
                for v in caps
                if v in ("completion", "embedding", "tools", "vision", "thinking")
            ],
            "context": next(
                (
                    v
                    for k, v in info.items()
                    if k.endswith(".context_length") and type(v) is int
                ),
                None,
            ),
        }

    async def catalog(self, details: bool = True) -> list[dict]:
        path = (
            "/tags"
            if self.local
            else "/models/user"
            if self.kind == "openrouter"
            else "/models"
        )
        data = await self.fetch(path)
        rows = data.get("models" if self.local else "data")
        if not isinstance(rows, list):
            raise Unavailable("Malformed model list.")
        result: list[dict] = []
        for row in rows[:1500]:
            if not isinstance(row, dict):
                raise Unavailable("Invalid model record.")
            name = row.get("name" if self.local else "id")
            if (
                not isinstance(name, str)
                or not model_id(name)
                or self.credential
                and self.credential in name
            ):
                continue
            if self.local and (
                row.get("remote_host")
                or row.get("remote_model")
                or name.endswith(("-cloud", ":cloud"))
            ):
                continue
            obj: dict = {"model": name, "capabilities": []}
            if self.local:
                size = row.get("size", 0)
                if type(size) is not int or size <= 0:
                    continue
                obj["mib"] = math.ceil(size / 1048576)
                if details and len(result) < 20:
                    obj.update(await self.inspect_local(name))
            else:
                if (
                    self.kind == "anthropic"
                    or self.kind == "openrouter"
                    and "text"
                    in (row.get("architecture") or {}).get("output_modalities", [])
                ):
                    obj["capabilities"] = ["chat"]
                context = row.get("context_length", row.get("max_input_tokens"))
                if type(context) is int:
                    obj["context"] = context
            result.append(obj)
        if rows and not result:
            raise Unavailable("No supported model IDs.")
        return result

    async def local_check(self, p: Profile):
        item = next(
            (x for x in await self.catalog(False) if x["model"] == p.model), None
        )
        if not item:
            raise Unavailable("Choose an installed local model.")
        if item["mib"] > p.model_mib:
            raise Unavailable("Installed model exceeds the size limit.")
        meta = await self.inspect_local(p.model)
        expected = "completion" if p.capability == "chat" else "embedding"
        if expected not in meta["capabilities"]:
            raise Unavailable("Unsupported model capability.")
        if meta["context"] and meta["context"] < p.context:
            raise Unavailable("Configured context exceeds the model limit.")

    async def chat(self, p: Profile, task: Task, prompt: str, a: Attempt) -> str:
        if p.capability != "chat" or task not in SCHEMAS:
            raise Unavailable("Task requires structured chat.")
        payload: dict[str, Any] = {
            "model": p.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
        if self.local:
            await self.local_check(p)
            payload.update(
                think=False,
                format=SCHEMAS[task].model_json_schema(),
                options={
                    **options(p),
                    "temperature": p.temperature or 0,
                    "num_predict": p.output,
                },
            )
            path = "/chat"
        elif self.kind == "anthropic":
            payload["max_tokens"] = p.output
            path = "/messages"
        else:
            payload[
                "max_completion_tokens" if self.kind == "openai" else "max_tokens"
            ] = p.output
            if p.temperature is not None:
                payload["temperature"] = p.temperature
            payload["response_format"] = {"type": "json_object"}
            path = "/chat/completions"
        data = await self.fetch(path, payload)
        usage = data if self.local else data.get("usage") or {}
        if not isinstance(usage, dict):
            raise Unavailable("Invalid usage data.")
        if self.kind == "anthropic":
            a.input = count(usage.get("input_tokens"))
            a.output = count(usage.get("output_tokens"))
            if (
                data["stop_reason"] != "end_turn"
                or len(data["content"]) != 1
                or data["content"][0]["type"] != "text"
            ):
                raise Unavailable("Incomplete or unsupported Claude reply.")
            raw = data["content"][0]["text"]
        else:
            a.input = count(
                usage.get("prompt_eval_count" if self.local else "prompt_tokens")
            )
            a.output = count(
                usage.get("eval_count" if self.local else "completion_tokens")
            )
            if not self.local and data["choices"][0].get("finish_reason") != "stop":
                raise Unavailable("Incomplete completion.")
            raw = extract(data, self.local, {}, False)
        if (a.output or 0) > p.output or (a.input or 0) + (a.output or 0) > p.context:
            raise Unavailable("Provider exceeded the token limits.")
        if not isinstance(raw, str) or self.credential and self.credential in raw:
            raise Unavailable("Invalid model content.")
        # FORGE performs stricter duplicate-key validation and retains evidence
        # of rejected edits through its own regeneration loop.
        if task != "forge":
            SCHEMAS[task].model_validate_json(raw)
        return raw


class Adapter:
    def __init__(
        self, p: Profile, task: Task, *, legacy: bool = False, transport: Any = None
    ):
        self.profile = p
        self.task = task
        self.contract = task
        self.legacy = legacy
        self.transport = transport
        self.version = handle(p, task) if not legacy else ""
        self.routed = False
        self.attempts: list[Attempt] = []
        self.error = ""
        self.cached = False

    async def close(self):
        pass

    async def models(self) -> list[str]:
        raise Unavailable("Use the explicit connection check.")

    async def generate(self, config: Inference, prompt: str, progress: dict) -> str:
        p = self.profile
        if (
            not config.share
            or p.external
            and (not config.external or config.kind != "compatible")
        ):
            raise Unavailable("External sharing was not approved.")
        if self.version and handle(p, self.task) != self.version:
            raise Unavailable("Provider configuration changed. Review again.")
        if len(prompt.encode()) + p.output > p.context:
            raise Unavailable("Prompt exceeds the configured context.")
        key = digest([p.model_dump(), self.task, self.contract, prompt])
        cache = p.cache and self.task in {"atlas", "watson"}
        if cache and key in CACHE and monotonic() - CACHE[key][0] < 300:
            self.cached = True
            progress.update(cached=True, calls=0)
            Attempt(p, self.task, True).finish("cached")
            return CACHE[key][1]
        progress["calls"] = 0
        for attempt in range(p.retries + 1):
            if self.routed and load().choose(self.task) != p:
                raise Unavailable("Task selection changed. Review again.")
            try:
                a = Attempt(p, self.task)
            except Unavailable as exc:
                self.error = str(exc)
                raise
            self.attempts.append(a)
            state = "failed"
            try:
                async with asyncio.timeout(p.timeout):
                    with LOCK:
                        if self.version and handle(p, self.task) != self.version:
                            raise Unavailable(
                                "Provider configuration changed. Review again."
                            )
                        client = Transport(p.provider, self.legacy, self.transport)
                    try:
                        progress["calls"] += 1
                        if self.task == "atlas":
                            progress["attempts"] = attempt + 1
                        if self.legacy and config.stream:
                            client.schema = SCHEMAS[self.contract].model_json_schema()
                            value = await client.generate(config, prompt, progress)
                            a.input = count(progress.get("input_tokens"))
                            a.output = count(progress.get("output_tokens"))
                            SCHEMAS[self.contract].model_validate_json(value)
                        else:
                            value = await client.chat(p, self.contract, prompt, a)
                    finally:
                        await client.close()
                for k, v in (("input_tokens", a.input), ("output_tokens", a.output)):
                    if v is not None:
                        progress[k] = v
                if self.task == "forge":
                    try:
                        Replacement.model_validate_json(value)
                    except ValueError:
                        state = "Invalid structured response."
                        return value
                state = "ok"
                if cache:
                    CACHE[key] = (monotonic(), value)
                    if len(CACHE) > 16:
                        CACHE.popitem(last=False)
                return value
            except asyncio.CancelledError:
                state = "cancelled"
                raise
            except (Transient, TimeoutError) as exc:
                state = str(exc) if isinstance(exc, Transient) else "Provider timeout."
                if attempt == p.retries:
                    raise Unavailable(state) from None
            except Unavailable as exc:
                state = str(exc)
                raise
            except (ValueError, TypeError, LookupError, AttributeError, RecursionError):
                state = "Invalid structured response."
                raise Unavailable(state) from None
            finally:
                self.error = "" if state == "ok" else state
                a.finish(state)
            await asyncio.sleep(0.3)
        raise Unavailable("Retry limit reached.")


def resolve(c: Inference, task: Task) -> Adapter:
    p = binding(task, c)
    client = Adapter(p, task, legacy=not c.model.startswith("managed/"))
    client.routed = not client.legacy
    return client


def approved(p: Profile) -> Inference:
    return Inference(
        kind="compatible" if p.external else "ollama",
        model=p.model,
        share=True,
        external=p.external,
        context=p.context,
        output=p.output,
        timeout=p.timeout,
        retries=0,
        stream=False,
        model_mib=p.model_mib,
    )
