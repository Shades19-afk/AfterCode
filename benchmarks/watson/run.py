"""Resumable local-only paired comparison. No external provider or project inputs."""

import argparse
import asyncio
import json
import sys
import time
from itertools import combinations
from pathlib import Path

import httpx
import psutil

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from cases import CASES, observations

from aftercode.atlas.contracts import Inference
from aftercode.bolt.models import digest
from aftercode.watson.engine import verified
from aftercode.watson.inference import rank
from aftercode.watson.models import Ranking, Usage
from aftercode.watson.reasoning import candidates, graph

CONFIG = Inference(model="qwen3.5:4b", share=True, timeout=45, context=4096, output=512)
EMPTY = Ranking(hypotheses=[])


def evaluate(records, edges, items, usage, start):
    claims = [
        {"cause": h.cause, "support": h.support}
        for h in items
        if getattr(h, "confidence", None) != "Insufficient evidence"
    ]
    pairs = {
        "".join(sorted([e.left, e.right]))
        for e in edges
        if e.relation != "contradiction"
    }
    for h in claims:
        pairs.update("".join(sorted(pair)) for pair in combinations(h["support"], 2))
    return {
        "claims": claims,
        "pairs": sorted(pairs),
        "usage": usage.model_dump(),
        "elapsed_ms": round(1000 * (time.monotonic() - start), 3),
    }


def score(rows):
    from oracle import KEY

    assert len(KEY) == len(CASES)

    def ratio(a, b):
        return [a, b, round(a / b, 4) if b else None]

    summary = {}
    for arm in "ABCD":
        top = three = answerable = valid = refs = unsupported = total = wrong = (
            pairs
        ) = abstain = unknown = alarms = healthy = 0
        times = []
        calls = inputs = outputs = 0
        for k, case in rows.items():
            data = case[arm]
            target, allowed, links = KEY[int(k) - 1]
            causes = [h["cause"] for h in data["claims"]]
            if target == "healthy":
                healthy += 1
                alarms += bool(causes)
            elif target == "abstain":
                unknown += 1
                abstain += not causes
            else:
                answerable += 1
                top += target in causes[:1]
                three += target in causes[:3]
            for item in data["claims"]:
                ids = item["support"]
                eligible = set(allowed.get(item["cause"], ""))
                refs += len(ids)
                valid += sum(i in eligible for i in ids)
                total += 1
                unsupported += not (
                    set(ids) <= eligible
                    and len(set(ids)) == len(ids)
                    and (item["cause"] != "acknowledgement" or set(ids) == eligible)
                )
            pairs += len(data["pairs"])
            wrong += len(set(data["pairs"]) - set(links))
            usage = data["usage"]
            calls += usage["calls"]
            inputs += usage["input_tokens"] or 0
            outputs += usage["output_tokens"] or 0
            times.append(usage["latency_ms"])
        summary[arm] = {
            "top1": ratio(top, answerable),
            "top3": ratio(three, answerable),
            "citations": ratio(valid, refs),
            "unsupported": ratio(unsupported, total),
            "incorrect_links": ratio(wrong, pairs),
            "abstention": ratio(abstain, unknown),
            "healthy_alarms": ratio(alarms, healthy),
            "calls": calls,
            "input_tokens": inputs,
            "output_tokens": outputs,
            "mean_inference_ms": round(sum(times) / len(times), 2),
        }
    return summary


async def measure(peak):
    while True:
        peak["python_mib"] = max(
            peak["python_mib"], round(psutil.Process().memory_info().rss / 1048576, 1)
        )
        total = 0
        for p in psutil.process_iter(["name", "memory_info"]):
            if "ollama" in (p.info["name"] or "").lower() and p.info["memory_info"]:
                total += p.info["memory_info"].rss
        peak["ollama_mib"] = max(peak["ollama_mib"], round(total / 1048576, 1))
        await asyncio.sleep(0.25)


async def main(args):
    base = "http://127.0.0.1:11434/api/"
    with httpx.Client(trust_env=False) as client:
        version = client.get(base + "version").json()["version"]
        model = next(
            m
            for m in client.get(base + "tags").json()["models"]
            if m["name"] == CONFIG.model
        )
    config = {
        "ollama": version,
        "model_digest": model["digest"],
        "settings": CONFIG.model_dump(),
        "cases": digest(CASES),
        "engine": digest(
            [
                p.read_text(encoding="utf8")
                for p in sorted((HERE.parents[1] / "aftercode/watson").glob("*.py"))
            ]
        ),
    }
    out = args.out
    saved = (
        json.loads(out.read_text())
        if out.exists()
        else {"config": config, "rows": {}, "peak": {"python_mib": 0, "ollama_mib": 0}}
    )
    if saved["config"] != config:
        raise ValueError("Use a new output file for changed settings, cases or engine")
    monitor = asyncio.create_task(measure(saved["peak"]))
    for i in range(min(args.limit, len(CASES))):
        key = str(i + 1)
        if key in saved["rows"]:
            continue
        records = observations(i)
        start = time.monotonic()
        edges = graph(records)
        local = candidates(records, edges)
        a = Usage()
        case = {
            "A": evaluate(
                records,
                edges,
                verified(EMPTY, local, records, "fixture", 1, a, 3),
                a,
                start,
            )
        }
        start = time.monotonic()
        b = Usage()
        raw = await rank(records, [], None, CONFIG, 3, b)
        case["B"] = evaluate(records, [], raw.hypotheses, b, start)
        start = time.monotonic()
        c = Usage()
        hybrid = await rank(records, edges, local, CONFIG, 3, c)
        if not hybrid.hypotheses and local.hypotheses:
            c.fallback = "Model abstained"
        case["C"] = evaluate(
            records, edges, hybrid.hypotheses or local.hypotheses, c, start
        )
        d = c.model_copy()
        checked = verified(hybrid, local, records, "fixture", 1, d, 3)
        case["D"] = evaluate(records, edges, checked, d, start)
        saved["rows"][key] = case
        saved["metrics"] = score(saved["rows"])
        if monitor.done():
            monitor.result()
        temp = out.with_suffix(".tmp")
        temp.write_text(json.dumps(saved, indent=2) + "\n")
        temp.replace(out)
        print(key, b.latency_ms, c.latency_ms, flush=True)
    monitor.cancel()
    print(json.dumps(saved["metrics"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-qwen", action="store_true", required=True)
    parser.add_argument("--limit", type=int, default=len(CASES))
    parser.add_argument("--out", type=Path, required=True)
    asyncio.run(main(parser.parse_args()))
