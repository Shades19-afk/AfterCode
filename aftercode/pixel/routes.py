import asyncio
import sqlite3

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import ValidationError

from ..scout.routes import active, body, invalid, pool, run_worker
from . import store
from .engine import Matrix
from .images import marked
from .models import Audit

router = APIRouter(prefix="/api/pixel")
running: dict[str, Matrix] = {}


@router.get("")
def history():
    return {"history": store.history(), "active": list(running)}


@router.post("")
async def start(request: Request):
    try:
        spec = Audit.model_validate_json(await body(request))
    except ValidationError as exc:
        raise invalid(exc) from exc
    if len(active) + len(running) >= 8:
        raise HTTPException(429, "Browser queue full")
    job = Matrix(spec)
    key = job.r.id
    running[key] = job
    task = asyncio.get_running_loop().run_in_executor(pool, run_worker, job)

    def finish(future: asyncio.Future) -> None:
        running.pop(key, None)
        if not future.cancelled():
            future.result()

    task.add_done_callback(finish)
    return {"id": key}


@router.get("/{run}")
async def report(run: str):
    job = running.get(run)
    if job:
        return {
            "id": run,
            "status": "Running",
            "completed": len(job.report["views"]),
            "total": len(job.spec.devices),
        }
    try:
        return store.read(run)
    except LookupError as exc:
        raise HTTPException(
            404, "Capture expired or unavailable. Check browser and storage."
        ) from exc


@router.post("/{run}/{device}/approve")
def approve(run: str, device: str):
    try:
        return {"version": store.approve(run, device)}
    except LookupError as exc:
        raise HTTPException(404, "Unknown capture") from exc
    except (ValueError, sqlite3.IntegrityError) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/{run}/{device}/{kind}")
def image(run: str, device: str, kind: str, issue: int | None = None):
    try:
        data = store.image(run, device, kind)
        if issue is not None:
            if issue < 0:
                raise LookupError
            data = marked(data, store.view_for(run, device)["issues"][issue]["box"])
        return Response(
            data,
            media_type="image/png",
            headers={
                "Cache-Control": "no-store",
                "Cross-Origin-Resource-Policy": "same-origin",
            },
        )
    except LookupError as exc:
        raise HTTPException(404, "Unknown screenshot") from exc
