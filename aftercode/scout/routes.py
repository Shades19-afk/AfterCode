import asyncio
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Protocol

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import ValidationError

from . import store
from .engine import Job
from .models import Config, Definition

router = APIRouter(prefix="/api/scout")
pool = ThreadPoolExecutor(
    max_workers=min(2, max(1, store.limit("AFTERCODE_SESSIONS", 1))),
    thread_name_prefix="scout",
)
active: dict[str, Job] = {}


class Worker(Protocol):
    async def execute(self) -> object: ...


def run_worker(job: Worker) -> None:
    # Windows ASGI servers may use a selector loop without subprocess support.
    factory = (
        getattr(asyncio, "ProactorEventLoop", None) if sys.platform == "win32" else None
    )
    with asyncio.Runner(loop_factory=factory) as runner:
        runner.run(job.execute())


async def body(request: Request) -> bytes:
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 65536:
            raise HTTPException(413, "Scenario exceeds 64 KiB")
        data.extend(chunk)
    return bytes(data)


def invalid(exc: ValidationError) -> HTTPException:
    error = exc.errors(include_input=False)[0]
    return HTTPException(422, " / ".join(map(str, error["loc"])) + " — " + error["msg"])


@router.get("/library")
def library():
    return store.definitions()


@router.post("/library")
async def save(request: Request, key: int | None = None):
    try:
        definition = Definition.model_validate_json(await body(request))
        return {"id": store.save_definition(definition, key)}
    except ValidationError as exc:
        raise invalid(exc) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/runs")
async def runs():
    return {"running": list(active), "history": store.history()}


@router.post("/runs")
async def start(request: Request):
    try:
        config = Config.model_validate_json(await body(request))
    except ValidationError as exc:
        raise invalid(exc) from exc
    if len(active) >= 8:
        raise HTTPException(429, "Browser queue full")
    job = Job(config)
    key = job.r.id
    active[key] = job
    loop = asyncio.get_running_loop()
    work = loop.run_in_executor(pool, run_worker, job)
    work.add_done_callback(lambda _: active.pop(key, None))
    return {"id": key}


def report(key: str) -> dict:
    if key in active:
        return json.loads(active[key].snapshot)
    try:
        return store.read(key)
    except LookupError as exc:
        raise HTTPException(404, "Unknown run") from exc


@router.get("/runs/{key}")
async def get_run(key: str):
    return report(key)


@router.get("/runs/{key}/stream")
async def stream(key: str):
    job = active.get(key)
    initial = report(key)

    async def frames():
        if not job:
            yield json.dumps(initial) + "\n"
            return
        previous = ""
        while not job.done.is_set():
            snapshot = job.snapshot
            if snapshot != previous:
                yield snapshot + "\n"
                previous = snapshot
            await asyncio.sleep(0.25)
        yield job.snapshot + "\n"

    return StreamingResponse(
        frames(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/runs/{key}/{command}")
async def control(key: str, command: str):
    job = active.get(key)
    if command == "remove" and not job:
        report(key)
        store.remove(key)
        return report(key)
    if not job:
        raise HTTPException(409, "Execution already finished")
    if command == "stop":
        job.stop.set()
    elif command == "pause":
        job.paused.set()
    elif command == "resume":
        job.paused.clear()
    else:
        raise HTTPException(400, "Unknown control")
    return {"requested": command}


@router.get("/runs/{key}/files/{name}")
async def artifact(key: str, name: str):
    headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
    job = active.get(key)
    if name == "preview" and job and job.preview:
        return Response(job.preview, media_type="image/jpeg", headers=headers)
    if (
        not re.fullmatch(r"[\w-]+\.(jpg|webm|zip)", name)
        or name not in report(key)["artifacts"]
    ):
        raise HTTPException(404, "Evidence unavailable")
    path = store.directory(key) / name
    if not path.is_file() or path.is_symlink():
        raise HTTPException(404, "Evidence expired")
    return FileResponse(path, headers=headers)
