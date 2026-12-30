"""Local, explicit FORGE requests. No audit can trigger generation."""

import asyncio
import json

from fastapi import APIRouter, HTTPException, Request, Response

from ..audit import store
from ..models.config import Profile, handle, load
from ..models.provider import Adapter
from ..scout.routes import body
from . import library
from .context import RISKS, Gate, investigation, preview
from .engine import generate
from .integrity import Refusal
from .models import Generate, Objective, Rejection

router = APIRouter(prefix="/forge")
running: dict[int, dict] = {}


def investigations(project: int):
    with store.database() as c:
        rows = c.execute(
            "SELECT report FROM centre_runs WHERE status IN ('completed','complete') ORDER BY rowid DESC LIMIT 40"
        )
        for row in rows:
            report = json.loads(row[0])
            if report.get("project") == project:
                yield from reversed(report.get("investigations", []))


@router.get("/{project}/library")
def library_for(project: int):
    choices = []
    for inv in investigations(project):
        handoff = (inv.get("decision") or {}).get("handoff", {})
        cause = handoff.get("candidate")
        choice = {
            "run": inv["run"],
            "investigation": inv["id"],
            "category": cause,
            "eligible": False,
            "reason": "No supported diagnosis for this repair category.",
            "evidence": handoff.get("evidence", []),
        }
        if cause in RISKS:
            try:
                objective = Objective(
                    project=project,
                    run=inv["run"],
                    investigation=inv["id"],
                    category=cause,
                    observed="",
                    expected="",
                    regression="",
                )
                path, symbol, _, _ = investigation(objective)
                choice.update(
                    eligible=True,
                    reason="Eligible for review. Add reproduction and regression criteria.",
                    path=path,
                    symbol=symbol,
                )
            except Gate as exc:
                choice["reason"] = str(exc)
            except (ValueError, ImportError, OSError, LookupError):
                choice["reason"] = "Source evidence unavailable."
        choices.append(choice)
    return {
        "investigations": choices,
        "history": library.history(project),
        "categories": list(RISKS),
    }


@router.get("/{project}/progress")
def progress(project: int):
    return running.get(project, {}).copy()


@router.post("/plan")
async def review(request: Request):
    try:
        q = Objective.model_validate_json(await body(request))
    except ValueError as exc:
        raise HTTPException(
            422, "Review project, category, text lengths and context limits."
        ) from exc
    return await asyncio.to_thread(preview, q)


class RoutedGenerate(Generate):
    selection: str = ""


@router.post("/generate")
async def propose(request: Request):
    try:
        job = RoutedGenerate.model_validate_json(await body(request))
        q = job.objective
        if job.selection:
            profile = load().choose("forge")
            if (
                not profile
                or job.selection != handle(profile, "forge")
                or q.window > profile.context
                or q.output > profile.output
            ):
                raise ValueError
        else:
            profile = Profile(provider="ollama", model="qwen3.5:4b")
        adapter = Adapter(
            profile.model_copy(
                update={"context": q.window, "output": q.output, "retries": 0}
            ),
            "forge",
        )
    except ValueError as exc:
        raise HTTPException(
            422, "Review the plan and approve both sharing and isolated preparation."
        ) from exc
    key = job.objective.project
    if key in running or len(running) >= 4:
        raise HTTPException(409, "Generation already active or queue full.")
    running[key] = {}
    try:
        return await generate(job, provider=adapter, status=running[key])
    except Refusal as exc:
        raise HTTPException(409, str(exc)) from exc
    except (ImportError, ValueError, OSError, LookupError) as exc:
        raise HTTPException(
            409, "Source or evidence unavailable. Review a new plan."
        ) from exc
    finally:
        running.pop(key, None)


@router.get("/candidate/{key}")
def inspect_candidate(key: str, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return library.view(key)
    except (ImportError, ValueError, OSError, LookupError) as exc:
        raise HTTPException(409, "Copy unavailable or integrity check failed.") from exc


@router.post("/candidate/{key}/export")
def export(key: str):
    v = inspect_candidate(key, Response())
    if v.stale or v.proposal.state == "Rejected":
        raise HTTPException(409, "Cannot export a stale or rejected proposal.")
    return Response(
        v.diff,
        media_type="text/x-diff",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="forge-{v.proposal.id}.patch"',
        },
    )


@router.post("/candidate/{key}/reject")
async def reject(key: str, request: Request):
    try:
        reason = Rejection.model_validate_json(await body(request))
        return await asyncio.to_thread(library.update, key, reason.reason)
    except (LookupError, ValueError) as exc:
        raise HTTPException(422, "Review candidate and rejection reason.") from exc


@router.delete("/candidate/{key}")
def cleanup(key: str):
    try:
        return library.update(key)
    except (LookupError, ValueError, OSError) as exc:
        raise HTTPException(
            409, "Cleanup could not safely complete. Check workspace integrity."
        ) from exc
