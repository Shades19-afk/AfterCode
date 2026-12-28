import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import history
from .audit.routes import router as audit_router
from .bolt.routes import router as bolt_router
from .engine import audit, discover, root_for
from .ingest import MAX_BYTES
from .nexus import router as nexus_router
from .orbit import Report, analyze
from .pixel.routes import router as pixel_router
from .scout.routes import router
from .tesla.routes import router as tesla_router

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="AfterCode")
app.include_router(router)
app.include_router(tesla_router)
app.include_router(nexus_router)
app.include_router(pixel_router)
app.include_router(bolt_router)
app.include_router(audit_router)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.middleware("http")
async def local(request: Request, call_next):
    if request.method != "GET" and (
        request.headers.get("x-aftercode") != "local"
        or request.headers.get("origin", str(request.base_url).rstrip("/"))
        != str(request.base_url).rstrip("/")
    ):
        return JSONResponse({"detail": "Local dashboard only"}, 403)
    return await call_next(request)


def db():
    path = Path(
        os.getenv("AFTERCODE_DB", str(Path.home() / ".aftercode" / "projects.db"))
    )
    path.parent.mkdir(exist_ok=True, parents=True)
    c = sqlite3.connect(path)
    c.execute(
        'CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY,path TEXT UNIQUE,framework TEXT,manager TEXT,report TEXT DEFAULT "[]")'
    )
    history.migrate(c)
    if c.execute("PRAGMA user_version").fetchone()[0] < 2:
        with c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("PRAGMA user_version").fetchone()[0] < 2:
                c.execute("""CREATE TABLE investigations(
                    id INTEGER PRIMARY KEY, created_at TEXT NOT NULL,
                    status TEXT NOT NULL, summary TEXT NOT NULL, report TEXT NOT NULL)""")
                c.execute("PRAGMA user_version = 2")
    return c


class Folder(BaseModel):
    path: str


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/projects")
def projects():
    with closing(db()) as c:
        return [
            {"id": i, "path": p, "framework": f, "manager": m, "events": json.loads(e)}
            for i, p, f, m, e in c.execute("SELECT * FROM projects ORDER BY id DESC")
        ]


@app.post("/api/projects")
def register(folder: Folder):
    try:
        p = discover(folder.path)
    except (RuntimeError, OSError, ValueError) as exc:
        raise HTTPException(400, "Enter an existing local project directory.") from exc
    with closing(db()) as c, c:
        c.execute(
            "INSERT OR IGNORE INTO projects(path,framework,manager) VALUES(?,?,?)",
            (p.path, p.framework, p.manager),
        )
        return {
            "id": c.execute(
                "SELECT id FROM projects WHERE path=?", (p.path,)
            ).fetchone()[0]
        }


@app.post("/api/projects/{key}/scan")
def scan(key: int):
    with closing(db()) as c:
        row = c.execute("SELECT path FROM projects WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown project")
    try:
        root = root_for(row[0])
        if str(root) != row[0]:
            raise ValueError()
        p = discover(row[0])
    except (RuntimeError, ValueError, OSError) as exc:
        raise HTTPException(400, "Project moved or inaccessible.") from exc

    def generate():
        results = []
        for event in audit(p.path):
            results.append(event.model_dump())
            yield event.model_dump_json() + "\n"
        with closing(db()) as c, c:
            report = json.dumps(results)
            history.save(c, key, report)
            c.execute(
                "UPDATE projects SET report=?, framework=?,manager=? WHERE id=?",
                (report, p.framework, p.manager, key),
            )

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@app.get("/api/projects/{key}/runs")
def runs(key: int):
    with closing(db()) as c:
        if not c.execute("SELECT 1 FROM projects WHERE id=?", (key,)).fetchone():
            raise HTTPException(404, "Unknown project")
        return [
            {"id": i, "finished_at": t, "warnings": w, "partial": bool(partial)}
            for i, t, w, partial in c.execute(
                "SELECT id,finished_at,warnings,partial FROM runs WHERE project_id=? ORDER BY id DESC",
                (key,),
            )
        ]


@app.get("/api/projects/{key}/compare")
def compare(key: int, before: int, after: int):
    if before >= after:
        raise HTTPException(400, "Choose an earlier baseline.")
    with closing(db()) as c:
        rows = c.execute(
            "SELECT report,partial FROM runs WHERE project_id=? AND id IN (?,?) ORDER BY id",
            (key, before, after),
        ).fetchall()
    if len(rows) != 2:
        raise HTTPException(404, "Unknown run for this project")
    return history.compare(rows[0][0], rows[1][0], bool(rows[1][1]))


def investigate(data: bytes):
    try:
        report = analyze(data)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    with closing(db()) as c, c:
        key = c.execute(
            "INSERT INTO investigations(created_at,status,summary,report) VALUES(?,?,?,?)",
            (
                report.created_at,
                report.status,
                report.summary,
                report.model_dump_json(),
            ),
        ).lastrowid
    return {"id": key, "report": report}


@app.post("/api/investigations")
async def import_log(request: Request):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Log exceeds 2 MiB.")
        data.extend(chunk)
    return await run_in_threadpool(investigate, bytes(data))


@app.get("/api/investigations")
def investigations(before: int | None = None):
    with closing(db()) as c:
        c.row_factory = sqlite3.Row
        return [
            dict(row)
            for row in c.execute(
                "SELECT id,created_at,status,summary FROM investigations WHERE (? IS NULL OR id<?) ORDER BY id DESC LIMIT 30",
                (before, before),
            )
        ]


@app.get("/api/investigations/{key}")
def investigation(key: int):
    with closing(db()) as c:
        row = c.execute(
            "SELECT report FROM investigations WHERE id=?", (key,)
        ).fetchone()
    if row is None:
        raise HTTPException(404, "Unknown investigation")
    return {"id": key, "report": Report.model_validate_json(row[0])}


if (ROOT / "web/out/index.html").is_file():
    app.mount("/", StaticFiles(directory=ROOT / "web/out", html=True))
