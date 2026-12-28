import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field

from ..scout.models import Strict
from ..scout.routes import body
from .boundary import registered
from .catalog import build, current, delete, excerpt, load
from .contracts import Citation
from .search import Index, Search, public
from .semantic import similarities
from .service import resolve_citation

router = APIRouter(prefix="/code")
worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="code-index")
jobs: dict[int, dict] = {}


class Command(Strict):
    action: Literal["update", "rebuild", "delete"]


def process(project: int, status: dict, action: str):
    try:
        if action == "delete":
            delete(project)
        else:
            build(project, status, action == "rebuild")
    except ImportError:
        status["error"] = "Install requirements-code.txt in the server environment."
    except Exception:  # noqa: BLE001 - project paths and source must not reach error output
        status["error"] = (
            "Index unavailable. Check the registered folder, ignore rules and size limits."
        )
    finally:
        status["running"] = False


@router.post("/{project}/index")
async def change(project: int, request: Request):
    try:
        cmd = Command.model_validate_json(await body(request))
        if cmd.action != "delete":
            registered(project)
    except (OSError, ValueError) as exc:
        raise HTTPException(
            422, "Choose a valid registered project and action"
        ) from exc
    if (
        jobs.get(project, {}).get("running")
        or sum(bool(x["running"]) for x in jobs.values()) >= 4
    ):
        raise HTTPException(409, "Index queue busy")
    jobs[project] = {"running": True}
    worker.submit(process, project, jobs[project], cmd.action)
    return {"queued": True}


def snapshot(project: int):
    files, state = load(project)
    if not state:
        return {}, {}, False
    valid, stale = current(registered(project), files)
    return valid, state, stale


@router.get("/{project}/status")
def status(project: int):
    progress = jobs.get(project, {}).copy()
    if progress.get("running"):
        return {"progress": progress}
    try:
        files, state, stale = snapshot(project)
    except (ValueError, OSError, ImportError) as exc:
        raise HTTPException(
            409, "Cannot verify project. Check parser installation and folder access."
        ) from exc
    git = state.get("git", {})
    history = [
        {**item, "paths": [p for p in item["paths"] if p in files]}
        for item in git.get("history", [])
    ]
    return {
        "progress": progress,
        "state": {k: v for k, v in state.items() if k != "git"},
        "stale": stale,
        "files": len(files),
        "symbols": sum(bool(c["symbol"]) for f in files.values() for c in f["chunks"]),
        "languages": Counter(f["language"] for f in files.values()),
        "git": bool(git),
        "history": [item for item in history if item["paths"]],
        "changes": {k: v for k, v in git.get("changes", {}).items() if k in files},
        "changed_symbols": {
            path: [
                c["symbol"] or "module" for c in files[path]["chunks"] if c["id"] in ids
            ][:32]
            for path, ids in git.get("changes", {}).items()
            if path in files
        },
    }


def prepare(project: int, s: Search):
    files, state, stale = snapshot(project)
    index = Index(files, state)
    ranked = (
        index.rank(s)
        if s.query
        else [
            public(c) for c in list(index.nodes.values())[s.offset : s.offset + s.top_k]
        ]
    )
    candidates = []
    if s.embedding and s.query and s.strategy == "hybrid":
        if not s.share_embeddings:
            raise ValueError("Require embedding consent")
        candidates = [
            {**h, "text": excerpt(project, h)}
            for h in index.rank(s.model_copy(update={"top_k": 12}))
        ]
    return index, ranked, candidates, stale


@router.post("/{project}/search")
async def search(project: int, request: Request):
    try:
        s = Search.model_validate_json(await body(request))
        index, hits, items, stale = await asyncio.to_thread(prepare, project, s)
    except (ValueError, OSError, ImportError) as exc:
        raise HTTPException(
            422, "Review project access, search limits and local sharing consent"
        ) from exc
    semantic = "off"
    if items:
        try:
            similarities_by_id = await similarities(s.embedding, s.query, items)
            hits = index.rank(s, semantic=similarities_by_id)
            semantic = "local reranking"
        except Exception:  # noqa: BLE001 - unavailable or malformed embedding service
            semantic = "unavailable · structural fallback"
    focus = s.focus or (hits[0]["id"] if hits else "")
    if focus and focus not in index.nodes:
        raise HTTPException(409, "Source changed. Refresh the index.")
    return {
        "hits": hits,
        "total": len(index.nodes),
        "stale": stale,
        "semantic": semantic,
        "graph": index.graph(focus, s.depth) if focus else None,
    }


@router.post("/{project}/verify")
async def verify_saved(project: int, request: Request):
    try:
        refs = References.model_validate_json(await body(request))
    except ValueError as exc:
        raise HTTPException(422, "Invalid citations") from exc
    return await asyncio.to_thread(stale_refs, project, refs.items)


class References(Strict):
    items: list[Citation] = Field(max_length=12)


def stale_refs(project: int, refs: list[Citation]) -> list[str]:
    files, _ = load(project)
    stale = []
    for ref in refs:
        try:
            excerpt(project, resolve_citation(project, ref, files))
        except (ValueError, OSError, ImportError):
            stale.append(ref.id)
    return stale


@router.post("/{project}/excerpt")
def view(project: int, ref: Citation):
    try:
        files, _ = load(project)
        chunk = resolve_citation(project, ref, files)
        return {"text": excerpt(project, chunk)}
    except (ValueError, OSError, ImportError) as exc:
        raise HTTPException(
            409,
            "Stale or unavailable source citation. Refresh the index and investigate again.",
        ) from exc
