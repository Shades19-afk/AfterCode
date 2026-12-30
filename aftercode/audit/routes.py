import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field, ValidationError

from ..atlas.contracts import Connection, Control, InvestigationRequest, Settings
from ..atlas.provider import Unavailable
from ..atlas.registry import registry
from ..atlas.scheduler import OPEN, recover
from ..bolt.routes import running as labs
from ..forge.routes import router as forge_router
from ..intelligence.routes import router as code_router
from ..models import operations as ai
from ..models.routes import discover
from ..models.routes import router as model_router
from ..pixel.routes import running as captures
from ..product import dashboard
from ..scout.routes import active, body, invalid, pool, run_worker
from ..watson.engine import investigate
from ..watson.models import Review
from . import store
from .engine import Run
from .models import Audit

router = APIRouter(prefix="/api/audits")
router.include_router(dashboard.router)
router.include_router(model_router)
router.include_router(code_router)
router.include_router(forge_router)
running: dict[str, Run] = {}


@router.get("/workspace/overview")
def overview():
    return dashboard.overview(set(running))


class RequestSpec(Audit):
    atlas: Settings = Field(default_factory=Settings)


@router.get("/evaluation")
def evaluation():
    """Only fixed, exported synthetic studies. No project access or live inference."""
    base = Path(__file__).resolve().parents[2] / "benchmarks" / "evaluation"
    try:
        studies = json.loads((base / "history.json").read_text(encoding="utf8"))
        path = base / "report.json"
        if path.is_file():
            studies["6D"] = json.loads(path.read_text(encoding="utf8"))
        return studies
    except (OSError, ValueError) as exc:
        raise HTTPException(
            503, "Recorded evaluation unavailable in this installation."
        ) from exc


@router.get("/registry")
async def agents():
    return list(registry.agents.values())


@router.post("/providers")
async def providers(request: Request):
    try:
        config = Connection.model_validate_json(await body(request))
    except ValidationError as exc:
        raise HTTPException(
            422, "Select a provider and approve external access if applicable"
        ) from exc
    try:
        catalog = await discover(config.kind, config.external, legacy=True)
        return {"models": [item["model"] for item in catalog]}
    except Unavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, "Unavailable or invalid provider response") from exc


@router.post("/{key}/control")
async def control(key: str, request: Request):
    try:
        command = Control.model_validate_json(await body(request))
    except ValidationError as exc:
        raise HTTPException(422, "Invalid control") from exc
    if key not in running or not running[key].mission.submit(command):
        raise HTTPException(409, "Decision no longer available")
    return {"requested": True}


@router.get("")
async def history():
    return {"history": store.history(set(running)), "active": list(running)}


@router.get("/{key}/frame/{child_id}")
async def frame(key: str, child_id: str):
    """Reuse the active job's masked preview. Never capture or store another image."""
    run = running.get(key)
    child = run.child if run else None
    headers = {
        "Cache-Control": "no-store",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    if not child or not child.preview or child.r.id != child_id:
        return Response(status_code=204, headers=headers)
    return Response(child.preview, media_type="image/jpeg", headers=headers)


@router.get("/{key}")
async def report(key: str, before: str | None = None):
    try:
        result = store.read(key, set(running), before)
        if (
            result["status"] == "interrupted"
            and result.get("mission")
            and any(t["state"] in OPEN for t in result["mission"]["tasks"])
        ):
            recover(result)
            store.save(
                {k: v for k, v in result.items() if k not in {"previous", "comparison"}}
            )
        run = running.get(key)
        child = run.child if run else None
        if child and child.preview and result.get("mission"):
            result["mission"]["preview"] = {"id": child.r.id, "frame": child.r.frame}
        return result
    except LookupError as exc:
        raise HTTPException(404, "Unknown or expired audit") from exc
    except ValueError as exc:
        raise HTTPException(409, "Choose an earlier compatible audit") from exc


investigating: dict[str, asyncio.Task] = {}


def historical(key: str) -> dict:
    try:
        r = store.read(key, set(running))
    except LookupError as exc:
        raise HTTPException(404, "Unknown or expired audit") from exc
    if key in running or r["status"] in {"running", "queued"}:
        raise HTTPException(409, "Wait for the audit to finish")
    return {k: v for k, v in r.items() if k not in {"previous", "comparison"}}


@router.post("/{key}/investigations")
async def investigate_saved(key: str, request: Request):
    try:
        options = InvestigationRequest.model_validate_json(await body(request))
        report = historical(key)
        if key in investigating or len(investigating) >= 8:
            raise HTTPException(409, "Investigation busy")
        adapter = ai.investigator(options)
        work = asyncio.create_task(investigate(report, options, adapter))
        investigating[key] = work
        try:
            result = await work
            ai.attribute(result, adapter)
        finally:
            investigating.pop(key, None)
    except Unavailable as exc:
        raise HTTPException(409, str(exc)) from None
    except asyncio.CancelledError as exc:
        raise HTTPException(409, "Investigation cancelled") from exc
    except ValueError as exc:
        raise HTTPException(422, "Invalid investigation selection or settings") from exc
    report = historical(key)
    history = report.setdefault("investigations", [])
    history.append(result.model_dump())
    if len(history) > 8:
        del history[1]
    store.save(report)
    return result


@router.post("/{key}/investigations/cancel")
async def cancel_saved(key: str):
    if key not in investigating:
        raise HTTPException(409, "No active investigation")
    investigating[key].cancel()
    return {"requested": True}


@router.post("/{key}/investigations/{item}/feedback")
async def feedback(key: str, item: str, request: Request):
    try:
        review = Review.model_validate_json(await body(request))
    except ValidationError as exc:
        raise HTTPException(422, "Invalid feedback") from exc
    report = historical(key)
    for row in report.get("investigations", []):
        if row["id"] == item:
            row["feedback"] = review.feedback
            store.save(report)
            return review
    raise HTTPException(404, "Unknown investigation")


@router.post("/{key}/cancel")
async def cancel(key: str):
    if key not in running:
        raise HTTPException(409, "Audit is no longer running")
    running[key].stop.set()
    return {"requested": True}


@router.post("")
async def start(request: Request):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 1048576:
            raise HTTPException(413, "Audit configuration exceeds 1 MiB")
        data.extend(chunk)
    try:
        spec = RequestSpec.model_validate_json(data)
        if len(active) + len(labs) + len(captures) + len(running) >= 8:
            raise HTTPException(429, "Browser queue full")
        planner = ai.bind(spec.atlas.inference, "atlas")
        investigator = ai.investigator(spec.atlas.watson) if spec.atlas.watson else None
        job = Run(spec, spec.atlas)
        job.mission.planning_provider = planner
        job.mission.watson_provider = investigator
        if planner:
            job.mission.progress.update(
                kind=planner.profile.provider, model=planner.profile.model
            )
    except Unavailable as exc:
        raise HTTPException(409, str(exc)) from None
    except ValidationError as exc:
        raise invalid(exc) from exc
    except (ValueError, RuntimeError, OSError) as exc:
        raise HTTPException(
            422,
            "Choose an existing local source folder or registered project. Ensure tasks and dependencies are unique, selected and acyclic.",
        ) from exc
    key = job.report["id"]
    store.save(job.report)
    running[key] = job
    work = asyncio.get_running_loop().run_in_executor(pool, run_worker, job)

    def finish(future: asyncio.Future):
        running.pop(key, None)
        if not future.cancelled():
            future.exception()

    work.add_done_callback(finish)
    return {"id": key}
