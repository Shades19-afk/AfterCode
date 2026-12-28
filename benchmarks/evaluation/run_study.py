"""Local paired evaluation. No answer keys or real project inputs."""

import argparse
import asyncio
import inspect
import json
import os
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from time import perf_counter

import httpx
import psutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from aftercode.api import db
from aftercode.atlas.contracts import Inference
from aftercode.bolt.models import digest
from aftercode.intelligence.catalog import build
from aftercode.intelligence.contracts import Picks, SourceOptions
from aftercode.intelligence.ranking import rankings
from aftercode.intelligence.reason import Reader, check, citation, prompt_for, propose
from aftercode.intelligence.service import protected, retrieve, verify
from aftercode.watson.attribution import review, route
from aftercode.watson.engine import verified
from aftercode.watson.models import Observation, Ranking, Usage
from aftercode.watson.reasoning import candidates, graph

CONFIG = Inference(model="qwen3.5:4b", share=True, cache=False, timeout=60)
MODES = [
    "lexical",
    "hybrid",
    "structural",
    "exact",
    "fusion",
    "functions",
    "diverse",
    "adaptive",
]


def fingerprint():
    base = ROOT / "aftercode"
    files = [
        *sorted((base / "intelligence").glob("*.py")),
        *(
            base / file
            for file in (
                "watson/attribution.py",
                "watson/reasoning.py",
                "watson/models.py",
                "watson/guidance.py",
                "atlas/contracts.py",
                "atlas/provider.py",
            )
        ),
        Path(__file__),
    ]
    return digest(
        [
            inspect.getsource(verified),
            CONFIG.model_dump(),
            *[f.read_text(encoding="utf8") for f in files],
        ]
    )


def setup(root, files):
    os.environ["AFTERCODE_DB"] = str(root / "evaluation.sqlite")
    projects = {}
    with closing(db()) as c, c:
        for path, text in files.items():
            p = root / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(text.encode())
        for i, name in enumerate(sorted({p.split("/")[0] for p in files}), 1):
            projects[name] = i
            c.execute(
                "insert into projects(id,path) values(?,?)", (i, str(root / name))
            )
    for name, i in projects.items():
        if build(i, {})["parsed"] != sum(p.startswith(name + "/") for p in files):
            raise ValueError("Fixture parse failed")
    return projects


def observations(case, project):
    _, query, *signals = case
    rows = []
    for n, s in enumerate(signals, 1):
        pair, _, result = s.partition(":")
        module, code = pair.split(".", 1)
        rows.append(
            Observation(
                id=f"e{n}",
                run="study",
                project=project,
                at=f"2026-12-28T00:00:0{n}Z",
                module=module,
                code=code,
                workflow="sample",
                result=result or "failure",
                reference=f"/event/{n}",
                condition=query if n == 1 else code,
                reliability="incomplete"
                if result == "missing"
                else "observed"
                if result == "pass"
                else "warning"
                if module == "TESLA"
                else "confirmed",
            )
        )
    return rows


def local_for(records):
    return verified(
        Ranking(hypotheses=[]),
        candidates(records, graph(records)),
        records,
        "study",
        records[0].project,
        Usage(),
        3,
    )


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)


def sample(peak):
    peak["python"] = max(
        peak["python"], round(psutil.Process().memory_info().rss / 1048576, 1)
    )
    total = sum(
        p.info["memory_info"].rss
        for p in psutil.process_iter(["name", "memory_info"])
        if p.info["memory_info"]
        and any(n in (p.info["name"] or "").lower() for n in ("ollama", "llama-server"))
    )
    peak["local_service"] = max(peak["local_service"], round(total / 1048576, 1))


async def monitor(peak):
    while True:
        await asyncio.to_thread(sample, peak)
        await asyncio.sleep(0.5)


def key_for(meta, records, hits):
    prompt, selected = prompt_for(records, records[0].condition, hits, CONFIG)
    return digest(
        [
            meta,
            Reader.schema,
            prompt,
            [r.model_dump() for r in records],
            [(h["id"], h["revision"], h["evidence"]) for h in selected],
        ]
    ), selected


def validate_usage(usage):
    if (
        usage.calls != 1
        or not usage.input_tokens
        or not usage.output_tokens
        or usage.fallback
        or usage.cached
    ):
        raise ValueError("Missing genuine inference measurement")


def claim(cause, evidence, path=None, symbol=None):
    return [cause, evidence, path, symbol]


def snapshot(h):
    return [
        h["path"],
        h["symbol"],
        h["start"],
        h["end"],
        h["revision"],
        h["evidence"],
        h["reasons"],
    ]


def evaluate(records, local, arm, hits, selected, picks):
    claims = []
    stages = []
    details = []
    if arm == "A":
        claims = [claim(h.cause, h.support) for h in local if not h.contradictions]
    elif arm in "BCD":
        for p in picks.leads:
            r = records[p.evidence - 1] if p.evidence <= len(records) else None
            hit = selected[p.source - 1] if 0 < p.source <= len(selected) else None
            claims.append(
                claim(
                    p.cause,
                    [r.id] if r else [],
                    hit["path"] if hit else "invalid" if p.source else None,
                    hit["symbol"] if hit else None,
                )
            )
    elif arm == "E":
        u = Usage()
        checked = check(picks, records, selected, records[0].project, u)
        stages = [
            f"{u.rejected} rejected by original alias, evidence and syntax checks"
        ]
        claims = [
            claim(h.cause, [h.citation.evidence], h.citation.path, h.citation.symbol)
            for h in checked
        ]
        if protected(local) or not claims:
            stages.append(
                "Specific lead protected" if protected(local) else "Local fallback"
            )
            claims = [claim(h.cause, h.support) for h in local if not h.contradictions]
    else:
        policy = "adaptive" if arm == "G" else "validated"
        _, routing = route(policy, records, local, hits, CONFIG.timeout, True)
        decision = review(
            policy, records, local, picks, selected, records[0].condition, routing
        )
        stages = (
            routing if arm == "G" else ["Review original hybrid proposals individually"]
        )
        for c in decision.claims:
            if c.cause:
                details.append(
                    c.model_dump(exclude={"source"})
                    | {"source": snapshot(c.source.model_dump()) if c.source else None}
                )
        for i in decision.ranking:
            item = decision.claims[i]
            ref = item.source
            claims.append(
                claim(
                    item.cause,
                    item.evidence,
                    ref.path if ref else None,
                    ref.symbol if ref else None,
                )
            )
    return {"claims": claims, "stages": stages, "review": details}


def prepare(case, project):
    records = observations(case, project)
    options = SourceOptions(project=project, query=case[1])
    local = local_for(records)
    ranking = rankings(project, records, options, {}, MODES)
    ranking["original lexical"] = retrieve(project, records, options, {}, lexical=True)
    ranking["original hybrid"] = retrieve(project, records, options, {})
    return records, local, ranking


def plan(records, local, ranking, arm):
    hits = ranking.get(
        {
            "C": "original lexical",
            "D": "original hybrid",
            "E": "original hybrid",
            "F": "original hybrid",
            "G": "adaptive",
        }.get(arm, ""),
        [],
    )
    call = arm != "A" and (
        arm != "G" or route("adaptive", records, local, hits, CONFIG.timeout, True)[0]
    )
    return hits, call


def dataset(split):
    if split == "development":
        import development as source
    else:
        import heldout as source
    return source.CASES, source.FILES


async def study(args, root):
    cases, files = dataset(args.split)
    freeze = {"candidate": fingerprint(), "inputs": digest([cases, files])}
    if args.split == "heldout" and freeze != json.loads(
        (HERE / "freeze.json").read_text()
    ):
        raise ValueError("Held-out input or frozen candidate changed")
    projects = setup(root, files)
    with httpx.Client(trust_env=False) as c:
        base = "http://127.0.0.1:11434/api/"
        model = next(
            m
            for m in c.get(base + "tags").json()["models"]
            if m["name"] == CONFIG.model
        )
        meta = {
            **freeze,
            "split": args.split,
            "settings": CONFIG.model_dump(),
            "model": model["digest"],
            "ollama": c.get(base + "version").json()["version"],
        }
    data = (
        json.loads(args.out.read_text(encoding="utf8"))
        if args.out.exists()
        else {
            "meta": meta,
            "calls": {},
            "rows": {},
            "peak": {"python": 0, "local_service": 0},
        }
    )
    if data["meta"] != meta:
        raise ValueError("Use a new checkpoint for changed settings")
    task = asyncio.create_task(monitor(data["peak"]))
    for i, case in enumerate(cases[: args.limit], 1):
        row = data["rows"].setdefault(str(i), {})
        if "G" in row:
            continue
        project = projects[case[0]]
        records, local, ranking = prepare(case, project)
        row["rankings"] = {
            k: [snapshot(h) for h in hits] for k, hits in ranking.items()
        }
        row["evidence"] = [r.model_dump() for r in records]
        for arm in "ABCDEFG":
            if arm in row:
                continue
            hits, call = plan(records, local, ranking, arm)
            selected = []
            picks = Picks(leads=[])
            key = None
            if call:
                key, selected = key_for(meta, records, hits)
                if key not in data["calls"]:
                    u = Usage()
                    verify(project, [citation(project, h) for h in selected])
                    picks, _ = await propose(records, case[1], hits, CONFIG, u)
                    validate_usage(u)
                    data["calls"][key] = {
                        "usage": u.model_dump(),
                        "response": picks.model_dump(),
                    }
                    print(i, arm, u.latency_ms, flush=True)
                saved = data["calls"][key]
                validate_usage(Usage(**saved["usage"]))
                picks = Picks(**saved["response"])
            start = perf_counter()
            result = evaluate(records, local, arm, hits, selected, picks)
            row[arm] = {
                **result,
                "key": key,
                "review_ms": round(1000 * (perf_counter() - start), 4),
            }
            if task.done():
                task.result()
            save(args.out, data)
    task.cancel()
    result = await asyncio.gather(task, return_exceptions=True)
    if not isinstance(result[0], asyncio.CancelledError):
        raise TypeError("Sampling failed")
    sample(data["peak"])
    save(args.out, data)
    print("complete", len(data["rows"]), len(data["calls"]), data["peak"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-qwen", action="store_true", required=True)
    parser.add_argument("--split", choices=["development", "heldout"], required=True)
    parser.add_argument("--limit", type=int, default=10000)
    parser.add_argument("--out", type=Path, required=True)
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(study(parser.parse_args(), Path(tmp)))
