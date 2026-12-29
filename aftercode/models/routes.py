"""Local settings only. Requests containing credentials never use automatic body errors."""

import asyncio
from typing import TypeVar

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field, ValidationError

from ..atlas.provider import Unavailable
from ..intelligence.search import Search
from ..scout.models import Strict, now
from ..scout.routes import body
from . import config, ledger, operations
from .config import TASKS, URLS, Credential, Kind, Profile, Settings, handle
from .hardware import hardware
from .provider import CACHE, Transport

router = APIRouter(prefix="/models")
checks: dict[str, dict] = {}
comparisons: dict[str, asyncio.Task] = {}
T = TypeVar("T", bound=Strict)


class Select(Strict):
    provider: Kind
    external: bool = False


class Comparison(operations.Compare):
    id: str = Field(pattern="^[a-f0-9]{32}$")


async def parse(request: Request, cls: type[T]) -> T:
    try:
        return cls.model_validate_json(await body(request))
    except ValidationError:
        raise HTTPException(
            422,
            "Invalid AI settings. Review the endpoint, model, capabilities, limits and selections.",
        ) from None


def status():
    settings = config.load()
    records = config.connections()
    providers = {}
    for kind, base in URLS.items():
        row = records.get(kind, {})
        configured = bool(
            row and (row["storage"] != "session" or row["account"] in config.SESSION)
        )
        providers[kind] = {
            "storage": row.get("storage"),
            "endpoint": row.get("endpoint", base),
            "configured": configured or kind == "ollama",
            "check": checks.get(kind),
        }
    return {
        "settings": settings,
        "providers": providers,
        "vault": config.vault() is not None,
        "tasks": TASKS,
        "review": operations.signature(settings.profiles),
    }


@router.get("")
def get(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return status()


@router.get("/choice/{task}")
def choose(task: config.Task):
    p = config.load().choose(task)
    if not p:
        return {"active": False, "categories": TASKS[task]}
    return {
        "active": True,
        "handle": handle(p, task),
        "profile": p,
        "categories": TASKS[task],
        "endpoint": config.connections()
        .get(p.provider, {})
        .get("endpoint", URLS[p.provider]),
    }


@router.get("/hardware")
def system():
    return hardware()


@router.get("/usage")
def usage():
    return ledger.dashboard()


@router.post("/settings")
async def update(request: Request):
    cfg = await parse(request, Settings)
    config.save(cfg)
    CACHE.clear()
    return status()


@router.post("/connect")
async def connect(request: Request):
    spec = await parse(request, Credential)
    try:
        config.connect(spec)
    except Unavailable as exc:
        raise HTTPException(409, str(exc)) from None
    checks.pop(spec.provider, None)
    return status()


@router.post("/disconnect")
async def disconnect(request: Request):
    spec = await parse(request, Select)
    try:
        config.disconnect(spec.provider)
    except Unavailable as exc:
        raise HTTPException(409, str(exc)) from None
    checks.pop(spec.provider, None)
    CACHE.clear()
    return status()


async def discover(kind: Kind, external: bool, legacy: bool = False) -> list[dict]:
    if kind != "ollama" and not external:
        raise Unavailable("Approve the external connection check first.")
    a = ledger.Attempt(Profile(provider=kind, model="catalog"), "discovery")
    state = "failed"
    try:
        async with asyncio.timeout(20):
            transport = Transport(kind, legacy)
            try:
                result = await transport.catalog()
                state = "ok"
                return result
            finally:
                await transport.close()
    except asyncio.CancelledError:
        state = "cancelled"
        raise
    except Unavailable as exc:
        state = str(exc)
        raise
    except (ValueError, LookupError, TypeError, TimeoutError, AttributeError):
        state = "Connection timed out or invalid catalog."
        raise Unavailable(state) from None
    finally:
        a.finish(state)


@router.post("/test")
async def test(request: Request):
    s = await parse(request, Select)
    try:
        catalog = await discover(s.provider, s.external)
    except Unavailable as exc:
        checks[s.provider] = {"at": now(), "state": str(exc)}
        raise HTTPException(503, str(exc)) from None
    checks[s.provider] = {
        "at": now(),
        "state": f"Catalog reachable · {len(catalog)} models",
    }
    return {"models": catalog, "check": checks[s.provider]}


@router.get("/investigations")
def investigations():
    return operations.sources()


@router.post("/compare")
async def compare(request: Request):
    spec = await parse(request, Comparison)
    if spec.id in comparisons or len(comparisons) >= 4:
        raise HTTPException(409, "Comparison busy.")
    work = asyncio.create_task(operations.compare(spec))
    comparisons[spec.id] = work
    try:
        return await work
    except asyncio.CancelledError:
        raise HTTPException(
            409, "Comparison cancelled. Sent requests may still be billed."
        ) from None
    except Unavailable as exc:
        raise HTTPException(422, str(exc)) from None
    except (LookupError, ValueError):
        raise HTTPException(422, "Investigation missing or invalid.") from None
    finally:
        comparisons.pop(spec.id, None)


@router.post("/compare/{key}/cancel")
async def cancel(key: str):
    if key not in comparisons:
        raise HTTPException(409, "No active comparison.")
    comparisons[key].cancel()
    return {"requested": True}


@router.post("/embed/{project}")
async def embeddings(project: int, request: Request):
    search = await parse(request, Search)
    try:
        return await operations.rerank(project, search)
    except (OSError, ValueError, ImportError, Unavailable, LookupError):
        raise HTTPException(422, "Review local index and embedding consent.") from None
