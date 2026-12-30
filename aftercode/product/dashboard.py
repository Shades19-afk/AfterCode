"""Small projections over existing checkpoints, no secondary history or migrations."""

import json
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, Response

from ..audit import store
from ..models import config
from .doctor import ROOT, check

router = APIRouter(prefix="/workspace")


@router.get("/doctor")
def doctor():
    rows = check(None)
    settings = config.load()
    rows.append(
        {
            "name": "External models",
            "state": "disabled" if settings.local_only else "awaiting permission",
            "detail": "Local-only setting is on."
            if settings.local_only
            else "Review sharing and limits before inference.",
        }
    )
    rows.append(
        {
            "name": "Model profiles",
            "state": "configured" if settings.profiles else "disabled",
            "detail": f"{len(settings.profiles)} saved · connections not tested",
        }
    )
    return rows


def overview(active: set[str]):
    with store.database() as c:
        items = []
        for row in c.execute(
            "SELECT report FROM centre_runs ORDER BY rowid DESC LIMIT 48"
        ):
            r = store.recover(json.loads(row[0]), active)
            areas = r["areas"]
            findings = [f for a in areas for f in a["findings"]]
            mission = r.get("mission") or {}
            items.append(
                {
                    **{
                        k: r.get(k)
                        for k in (
                            "id",
                            "scope",
                            "started",
                            "project",
                            "mode",
                            "status",
                            "target",
                            "duration",
                        )
                    },
                    "tested": sum(a["status"] == "tested" for a in areas),
                    "total": len(areas),
                    "confirmed": sum(f["level"] == "confirmed" for f in findings),
                    "warnings": sum(f["level"] == "warning" for f in findings),
                    "pending": sum(
                        t["state"] == "approval" for t in mission.get("tasks", [])
                    )
                    if r["id"] in active
                    else 0,
                }
            )
        return items


Variant = Literal["broken", "fixed"]


@router.get("/sample/{variant}/")
def sample(variant: Variant):
    # Only the bundled, known fixture. No paths or markup from the request.
    path = ROOT / "examples/scout/index.html"
    page = path.read_text(encoding="utf8").replace(
        "FIXED_MODE", str(variant == "fixed").lower()
    )
    return HTMLResponse(
        page,
        headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; form-action 'none'; frame-ancestors 'none'"
        },
    )


@router.get("/sample/{variant}/inventory")
def inventory(variant: Variant):
    if variant == "broken":
        raise HTTPException(503, "Stock unavailable")
    return {"items": []}


@router.get("/sample/fixed/badge.svg")
def badge():
    return Response(
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><circle cx="16" cy="16" r="14" fill="mediumseagreen"/></svg>',
        media_type="image/svg+xml",
    )
