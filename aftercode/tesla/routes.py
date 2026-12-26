import asyncio

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import ValidationError

from ..scout.routes import body, invalid, pool, run_worker
from .export import markdown, typescript
from .planner import Approval
from .runtime import Campaign, Selection, Settings

router = APIRouter(prefix="/api/tesla")
campaigns: dict[str, Campaign] = {}


def lookup(key: str) -> Campaign:
    if key not in campaigns:
        raise HTTPException(404, "Plan expired. Discover the interface again.")
    return campaigns[key]


def enqueue(c: Campaign) -> dict:
    work = asyncio.get_running_loop().run_in_executor(pool, run_worker, c)

    def finish(task):
        if not task.cancelled() and task.exception():
            c.phase = "error"
            c.notice = "SCOUT execution interrupted. Review saved evidence."
            c.busy = False

    work.add_done_callback(finish)
    return {"id": c.id}


@router.post("/discover")
async def discover(request: Request):
    try:
        settings = Settings.model_validate_json(await body(request))
        c = Campaign(settings)
    except ValidationError as exc:
        raise invalid(exc) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if len(campaigns) >= 8:
        idle = next((key for key, item in campaigns.items() if not item.busy), None)
        if not idle:
            raise HTTPException(429, "Planning queue full")
        del campaigns[idle]
    campaigns[c.id] = c
    return enqueue(c)


@router.get("/{key}")
async def status(key: str):
    return lookup(key).snapshot()


@router.get("/{key}/frame")
async def frame(key: str):
    job = lookup(key).child
    if not job or not job.preview:
        raise HTTPException(404, "Frame unavailable")
    return Response(
        job.preview, media_type="image/jpeg", headers={"Cache-Control": "no-store"}
    )


@router.post("/{key}/execute")
async def execute(key: str, request: Request):
    c = lookup(key)
    try:
        c.prepare(Selection.model_validate_json(await body(request)))
    except ValidationError as exc:
        raise invalid(exc) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return enqueue(c)


@router.post("/{key}/export")
async def export(key: str, request: Request):
    try:
        case = lookup(key).resolve(Approval.model_validate_json(await body(request)))
        return {
            "scenario": case.scenario,
            "typescript": typescript(case),
            "markdown": markdown(case),
        }
    except ValidationError as exc:
        raise invalid(exc) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/{key}/{command}")
async def control(key: str, command: str):
    c = lookup(key)
    if command == "pause":
        c.paused.set()
    elif command == "resume":
        c.paused.clear()
    elif command == "stop":
        c.stop.set()
    else:
        raise HTTPException(400, "Unknown control")
    return {"requested": command}
