"""Explicit local-only, resumable paired source retrieval experiment."""

import argparse
import asyncio
import json
import os
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from time import perf_counter

import httpx
import psutil
from cases import CASES, FILES

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from aftercode.api import db
from aftercode.atlas.contracts import Inference
from aftercode.bolt.models import digest
from aftercode.intelligence.catalog import build
from aftercode.intelligence.contracts import SourceOptions
from aftercode.intelligence.reason import check, propose
from aftercode.intelligence.service import protected, retrieve
from aftercode.watson.engine import verified
from aftercode.watson.models import Observation, Ranking, Usage
from aftercode.watson.reasoning import candidates, graph

CONFIG = Inference(model="qwen3.5:4b", share=True, cache=False, timeout=60)


def snapshot(out, data):
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    tmp.replace(out)


def setup(root: Path):
    os.environ["AFTERCODE_DB"] = str(root / "data.sqlite")
    indexes = {}
    with closing(db()) as c, c:
        for path, body in FILES.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf8")
        for i, name in enumerate(sorted({p.split("/")[0] for p in FILES}), 1):
            c.execute(
                "insert into projects(id,path) values (?,?)", (i, str(root / name))
            )
    for i, name in enumerate(sorted({p.split("/")[0] for p in FILES}), 1):
        start = perf_counter()
        a = build(i, {})
        elapsed = (perf_counter() - start) * 1000
        b = build(i, {})
        if (
            a["parsed"] != sum(p.startswith(name + "/") for p in FILES)
            or b["reused"] != a["parsed"]
        ):
            raise ValueError("Unindexed fixture")
        indexes[name] = {
            "project": i,
            "files": a["parsed"],
            "cold_ms": round(elapsed, 2),
            "repeat_ms": b["ms"],
        }
    return indexes


def prediction(cause, hit=None):
    return [cause, hit["path"] if hit else None, hit["symbol"] if hit else None]


async def sample(peak):
    while True:
        peak["python_mib"] = max(
            peak["python_mib"], round(psutil.Process().memory_info().rss / 1048576, 1)
        )
        rss = sum(
            p.info["memory_info"].rss
            for p in psutil.process_iter(["name", "memory_info"])
            if p.info["memory_info"] and "ollama" in (p.info["name"] or "").lower()
        )
        peak["ollama_mib"] = max(peak["ollama_mib"], round(rss / 1048576, 1))
        await asyncio.sleep(0.3)


async def main(args, root):
    with httpx.Client(trust_env=False) as c:
        base = "http://127.0.0.1:11434/api/"
        model = next(
            m
            for m in c.get(base + "tags").json()["models"]
            if m["name"] == CONFIG.model
        )
        version = c.get(base + "version").json()["version"]
    indexes = setup(root)
    meta = {
        "settings": CONFIG.model_dump(),
        "digest": model["digest"],
        "ollama": version,
        "inputs": digest([CASES, FILES]),
        "protocol": 1,
    }
    out = args.out
    data = (
        json.loads(out.read_text())
        if out.exists()
        else {
            "meta": meta,
            "indexes": indexes,
            "rows": {},
            "peak": {"python_mib": 0, "ollama_mib": 0},
        }
    )
    if data["meta"] != meta:
        raise ValueError("Use a fresh result file")
    monitor = asyncio.create_task(sample(data["peak"]))
    for n, (repo, query, module, code, result) in enumerate(CASES[: args.limit], 1):
        row = data["rows"].setdefault(str(n), {})
        project = indexes[repo]["project"]
        records = [
            Observation(
                id="e1",
                project=project,
                run="synthetic",
                at="2026-01-01T00:00:00Z",
                reference="/test",
                module=module,
                code=code,
                result=result,
                condition=query,
                reliability="incomplete"
                if result == "missing"
                else "warning"
                if module == "TESLA"
                else "observed"
                if result == "pass"
                else "confirmed",
            )
        ]
        local = verified(
            Ranking(hypotheses=[]),
            candidates(records, graph(records)),
            records,
            "synthetic",
            project,
            Usage(),
            3,
        )
        row["A"] = {"claims": [prediction(h.cause) for h in local]}
        for arm in "BCD":
            if arm in row:
                continue
            start = perf_counter()
            hits = (
                []
                if arm == "B"
                else retrieve(
                    project,
                    records,
                    SourceOptions(project=project, query=query),
                    {},
                    lexical=arm == "C",
                )
            )
            elapsed = round(1000 * (perf_counter() - start), 3)
            usage = Usage()
            picks, selected = await propose(records, query, hits, CONFIG, usage)
            claims = []
            for pick in picks.leads:
                hit = (
                    selected[pick.source - 1]
                    if 1 <= pick.source <= len(selected) and pick.evidence == 1
                    else None
                )
                claims.append(
                    prediction(pick.cause, hit)
                    if hit or not pick.source and pick.evidence == 1
                    else [pick.cause, "invalid", "invalid"]
                )
            row[arm] = {
                "hits": [[h["path"], h["symbol"]] for h in hits],
                "ms": elapsed,
                "claims": claims,
                "usage": usage.model_dump(),
            }
            if arm == "D":
                checked = check(picks, records, selected, project, usage)
                valid = [prediction(h.cause, h.citation.model_dump()) for h in checked]
                keep = protected(local)
                row["E"] = {
                    "claims": row["A"]["claims"]
                    if keep
                    else valid or row["A"]["claims"],
                    "protected": keep,
                    "rejected": usage.rejected,
                }
            if monitor.done():
                monitor.result()
            snapshot(out, data)
            print(n, arm, usage.latency_ms, flush=True)
    monitor.cancel()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-qwen", action="store_true", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=len(CASES))
    with tempfile.TemporaryDirectory() as root:
        asyncio.run(main(parser.parse_args(), Path(root)))
