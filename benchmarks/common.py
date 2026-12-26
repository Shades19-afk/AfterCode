import hashlib
import json
import os
import platform
import sys
import threading
import time
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path

import psutil

from .server import ROOT, serve

OUT = ROOT / "results"


def verify():
    frozen = json.loads((ROOT / "frozen.json").read_text())
    current = {
        f.relative_to(ROOT.parent).as_posix(): hashlib.sha256(
            f.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for folder in ["scout", "tesla"]
        for f in (ROOT.parent / "aftercode" / folder).glob("*.py")
    }
    if current != frozen:
        raise RuntimeError(
            "Frozen engine changed. Use a matching checkout for baseline measurement."
        )


def write(path: Path, data: object):
    path.write_text(
        json.dumps(data, ensure_ascii=True, indent=2) + "\n", encoding="utf8"
    )


@contextmanager
def target(app: str, variant: str):
    with serve(app, variant) as http:
        worker = threading.Thread(target=http.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{http.server_port}/"
        finally:
            http.shutdown()
            worker.join()


@contextmanager
def measure(phase: str, folder: str):
    verify()
    started = time.monotonic()
    env = {
        "AFTERCODE_DB": folder + "/session.db",
        "AFTERCODE_ARTIFACTS": folder + "/artifacts",
        "AFTERCODE_KEEP_RUNS": "500",
        "AFTERCODE_ARTIFACT_MB": "512",
        "AFTERCODE_STAGING_ORIGINS": "",
    }
    os.environ.update(env)
    info: dict[str, object] = {
        "system": platform.platform(),
        "python": sys.version.split()[0],
        "playwright": version("playwright"),
        "psutil": version("psutil"),
        "logical_cpus": os.cpu_count(),
        "ram_bytes": psutil.virtual_memory().total,
    }
    usage = {"peak_tree_rss": 0, "samples": 0}
    process = psutil.Process()
    done = threading.Event()

    def sample():
        while not done.wait(0.25):
            total = 0
            for p in [process, *process.children(recursive=True)]:
                try:
                    total += p.memory_info().rss
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            usage["peak_tree_rss"] = max(usage["peak_tree_rss"], total)
            usage["samples"] += 1

    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    try:
        yield
    finally:
        done.set()
        sampler.join()
        verify()
        info["seconds"] = round(time.monotonic() - started, 2)
        write(OUT / (phase + "-environment.json"), info | usage)
        print(phase, info["seconds"], flush=True)


def record(r):
    return {
        "id": r.id,
        "status": r.status,
        "ms": r.duration_ms,
        "message": r.message,
        "steps": [
            [s.id, s.action, s.status, s.expected, s.actual]
            for s in r.steps
            if s.action != "load" or s.status != "passed"
        ],
        "events": [
            [e.step, e.kind, e.message] for e in r.events if e.kind != "console error"
        ][:8],
    }
