import asyncio

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError

from ..pixel.routes import running as captures
from ..scout.routes import active, body, invalid, pool, run_worker
from . import store
from .engine import Lab
from .models import Budget, Experiment, Project

router = APIRouter(prefix="/api/bolt")
running: dict[str, Lab] = {}


@router.get("")
async def history():
    return {"history": store.history(), "active": list(running)}


@router.post("/limits")
async def limits(request: Request, save: bool = False):
    try:
        data = await body(request)
        if save:
            budget = Budget.model_validate_json(data)
            return store.budgets(budget, budget.limits)
        return store.budgets(Project.model_validate_json(data))
    except ValidationError as exc:
        raise invalid(exc) from exc
    except ValueError as exc:
        raise HTTPException(422, "Unknown project") from exc


@router.post("")
async def start(request: Request):
    try:
        spec = Experiment.model_validate_json(await body(request))
        limits = store.budgets(spec)
    except ValidationError as exc:
        raise invalid(exc) from exc
    except ValueError as exc:
        raise HTTPException(422, "Unknown project") from exc
    if len(active) + len(captures) + len(running) >= 8:
        raise HTTPException(429, "Browser queue full")
    job = Lab(spec, limits)
    key = job.r.id
    running[key] = job
    work = asyncio.get_running_loop().run_in_executor(pool, run_worker, job)
    work.add_done_callback(lambda _: running.pop(key, None))
    return {"id": key}


@router.get("/{key}")
def result(key: str, before: str | None = None):
    if job := running.get(key):
        return {
            "status": "Running",
            "completed": job.completed,
            "total": job.spec.count,
        }
    try:
        return store.read(key, before)
    except LookupError as exc:
        raise HTTPException(404, "Run expired or unavailable. Check storage.") from exc
