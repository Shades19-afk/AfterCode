"""Offline scoring and exact replay. Only this side of the experiment imports answers."""

import argparse
import json
import math
import tempfile
from pathlib import Path
from statistics import mean, median

from answers import HEALTHY, SECONDARY, TARGETS
from run_study import (
    CONFIG,
    HERE,
    Picks,
    Usage,
    dataset,
    digest,
    evaluate,
    fingerprint,
    key_for,
    plan,
    prepare,
    setup,
    snapshot,
    validate_usage,
)

ARMS = {
    "A": "Original rules",
    "B": "Qwen alone",
    "C": "Original lexical",
    "D": "Original hybrid",
    "E": "Original validation",
    "F": "Claim review",
    "G": "Adaptive",
}
RETRIEVAL = {
    "C": "original lexical",
    "D": "original hybrid",
    "E": "original hybrid",
    "F": "original hybrid",
    "G": "adaptive",
}


def ratio(a, b):
    return [a, b, round(a / b, 5) if b else None]


def wilson(a, b):
    z = 1.96
    center = a + z * z / 2
    width = z * math.sqrt(a * (b - a) / b + z * z / 4)
    return [round((center + side * width) / (b + z * z), 4) for side in (-1, 1)]


def diagnostic_lists(records, query, original):
    """Post-run sensitivities only. Never feed these extra lists back to a model."""
    from aftercode.intelligence.catalog import load
    from aftercode.intelligence.search import Index, Search

    index = Index(*load(records[0].project))

    def shortlist(depth, merge):
        pool = {}
        for r in records[:12]:
            if r.result != "failure" or r.reliability == "incomplete":
                continue
            search = Search(
                query=(query + " " + r.code + " " + r.stage).strip(),
                depth=depth,
                top_k=5,
            )
            for hit in index.rank(search, None, r.location, r.path, r.component):
                key = (hit["id"], None if merge else r.id)
                if key not in pool or pool[key]["score"] < hit["score"]:
                    pool[key] = {**hit, "evidence": r.id}
        return [
            snapshot(h) for h in sorted(pool.values(), key=lambda h: -h["score"])[:5]
        ]

    if shortlist(1, True) != original:
        raise ValueError("Unexpected hybrid reference order")
    return {
        "rankings": {
            "hybrid without proximity": shortlist(0, True),
            "hybrid before evidence merge": shortlist(1, False),
        }
    }


def verify(data):
    cases, files = dataset("heldout")
    freeze = json.loads((HERE / "freeze.json").read_text())
    if freeze != {"inputs": digest([cases, files]), "candidate": fingerprint()} or any(
        data["meta"][k] != v for k, v in freeze.items()
    ):
        raise ValueError("Candidate or inputs changed")
    if (
        data["meta"]["split"] != "heldout"
        or data["meta"]["settings"] != CONFIG.model_dump()
        or len(TARGETS) != len(cases)
        or set(data["rows"]) != {str(n + 1) for n in range(len(cases))}
    ):
        raise ValueError("Incomplete or incompatible run")
    seen = set()
    diagnostics = []
    with tempfile.TemporaryDirectory() as tmp:
        projects = setup(Path(tmp), files)
        for n, case in enumerate(cases, 1):
            row = data["rows"][str(n)]
            records, local, ranking = prepare(case, projects[case[0]])
            if row["evidence"] != [r.model_dump() for r in records] or row[
                "rankings"
            ] != {k: [snapshot(h) for h in v] for k, v in ranking.items()}:
                raise ValueError("Changed observations or retrieval")
            diagnostics.append(
                diagnostic_lists(records, case[1], row["rankings"]["original hybrid"])
            )
            for arm in ARMS:
                hits, call = plan(records, local, ranking, arm)
                key = None
                selected = []
                picks = Picks(leads=[])
                if call:
                    key, selected = key_for(data["meta"], records, hits)
                    entry = data["calls"][key]
                    usage = Usage(**entry["usage"])
                    validate_usage(usage)
                    if (
                        usage.model != CONFIG.model
                        or usage.provider != "ollama"
                        or usage.included != len(selected)
                    ):
                        raise ValueError("Wrong provider or context")
                    picks = Picks(**entry["response"])
                    seen.add(key)
                result = evaluate(records, local, arm, hits, selected, picks)
                if key != row[arm]["key"] or any(
                    row[arm][k] != v for k, v in result.items()
                ):
                    raise ValueError(f"Replay failed on {n} {arm}")
    if seen != set(data["calls"]) or min(data["peak"].values()) <= 0:
        raise ValueError("Inconsistent usage or missing samples")
    return diagnostics


def retrieval(rows, mode):
    ranks = [[], []]
    total = duplicates = symbols = paths = 0
    for row, target in zip(rows, TARGETS, strict=True):
        if not target:
            continue
        hits = row["rankings"][mode]
        total += len(hits)
        paths += len({h[0] for h in hits})
        symbols += sum(bool(h[1]) for h in hits)
        duplicates += len(hits) - len({tuple(h[:4]) for h in hits})
        for width, rr in enumerate(ranks, 1):
            rr.append(
                next(
                    (
                        i
                        for i, h in enumerate(hits, 1)
                        if tuple(h[:width]) == target[:width]
                    ),
                    0,
                )
            )
    stats = {
        "chunks": total,
        "duplicates": duplicates,
        "symbols": symbols,
        "unique_paths": paths,
    }
    for name, rr in zip(["file", "function"], ranks, strict=True):
        stats[name + "_at_1_3_5"] = [sum(0 < r <= k for r in rr) for k in (1, 3, 5)]
        stats[name + "_mrr"] = round(mean(1 / r if r else 0 for r in rr), 4)
    stats["relevance"] = ratio(stats["function_at_1_3_5"][-1], total)
    return stats


def grade(n, target, claim, hits):
    cause, ids, path, symbol = claim
    ref = path is not None
    exists = bool(ref and any(h[:2] == [path, symbol] and [h[5]] == ids for h in hits))
    correct = bool(target and exists and (path, symbol) == target[:2] and ids == ["e1"])
    supported = bool(
        target and cause == target[2] and ids == ["e1"] and (not ref or correct)
    ) or (cause == SECONDARY.get(n) and ids == ["e2"] and not ref)
    return supported, exists, correct


def measure(rows, calls, arm):
    one = three = answerable = coverage = abstained = alarms = wrong = gains = (
        losses
    ) = 0
    valid = cited = claims = supported = resolved = invalid_overrides = overrides = 0
    decisions = accurate = joint = 0
    usage = []
    for n, (row, t) in enumerate(zip(rows, TARGETS, strict=True), 1):
        a = row[arm]
        output = a["claims"]
        if a["key"]:
            usage.append(calls[a["key"]]["usage"])
        hits = row["rankings"].get(RETRIEVAL.get(arm), [])
        if t:
            answerable += 1
            coverage += bool(output)
            first = bool(output and output[0][0] == t[2])
            one += first
            three += any(c[0] == t[2] for c in output[:3])
            joint += first and grade(n, t, output[0], hits)[2]
            baseline = row["A"]["claims"]
            correct = bool(baseline and baseline[0][0] == t[2])
            gains += first and not correct
            losses += correct and not first
            overrides += bool(correct and output and not first)
            model = row["D"]["claims"]
            if model and model[0][0] == t[2]:
                invalid_overrides += bool(
                    not first and output and baseline and output[0] == baseline[0]
                )
        else:
            abstained += not output
            alarms += n in HEALTHY and bool(output)
        wrong += bool(output and (not t or output[0][0] != t[2]))
        for item in output:
            ok, exists, correct = grade(n, t, item, hits)
            claims += 1
            supported += ok
            resolved += exists
            cited += item[2] is not None
            valid += correct
        for item in a["review"]:
            if item["category"] != "source":
                continue
            src = item["source"]
            ok = bool(
                src
                and grade(n, t, [item["cause"], item["evidence"], *src[:2]], hits)[0]
            )
            decisions += 1
            accurate += item["retained"] == ok
    times = sorted(u["latency_ms"] for u in usage)
    d_ok = sum(
        bool(t and r["D"]["claims"] and r["D"]["claims"][0][0] == t[2])
        for r, t in zip(rows, TARGETS, strict=True)
    )
    return {
        "name": ARMS[arm],
        "top1": ratio(one, answerable),
        "top3": ratio(three, answerable),
        "interval": wilson(one, answerable),
        "joint": ratio(joint, answerable),
        "coverage": ratio(coverage, answerable),
        "conditional": ratio(one, coverage),
        "healthy_alarms": ratio(alarms, len(HEALTHY)),
        "abstention": ratio(abstained, len(rows) - answerable),
        "abstained_all": ratio(answerable - coverage + abstained, len(rows)),
        "false": ratio(wrong, len(rows)),
        "correct_citations": ratio(valid, cited),
        "resolved": ratio(resolved, cited),
        "supported": ratio(supported, claims),
        "unsupported": ratio(claims - supported, claims),
        "review_accuracy": ratio(accurate, decisions),
        "gained": gains,
        "lost": losses,
        "overrides": ratio(overrides, one - gains + losses),
        "fallback_error": ratio(invalid_overrides, d_ok) if arm in "EFG" else None,
        "calls": len(usage),
        "input_tokens": sum(u["input_tokens"] for u in usage),
        "output_tokens": sum(u["output_tokens"] for u in usage),
        "median_ms": median(times) if times else None,
        "p95_ms": times[math.ceil(len(times) * 0.95) - 1] if times else None,
    }


def report(data):
    diagnostics = verify(data)
    rows = [data["rows"][str(i + 1)] for i in range(len(TARGETS))]
    cases = []
    for n, (row, target) in enumerate(zip(rows, TARGETS, strict=True), 1):
        info = {
            "id": n,
            "target": target[2] if target else None,
            "expected": list(target[:2]) if target else None,
            "secondary": SECONDARY.get(n),
            "evidence": [
                f"{r['id']} {r['module']} {r['code']} {r['result']} · {r['condition']}"
                for r in row["evidence"]
            ],
            "arms": {},
            "outcomes": {},
        }
        for a in ARMS:
            claims = row[a]["claims"]
            hits = row["rankings"].get(RETRIEVAL.get(a), [])
            notes = list(row[a]["stages"])
            if a in RETRIEVAL and target:
                rank = next(
                    (i for i, h in enumerate(hits, 1) if tuple(h[:2]) == target[:2]),
                    None,
                )
                notes.append(
                    f"Target rank {rank}" if rank else "Target missed by retrieval"
                )
            notes.extend(
                f"{c[0]} · "
                + (
                    "supported"
                    if grade(n, target, c, hits)[0]
                    else "unsupported or misattributed"
                )
                for c in claims
            )
            if not claims:
                notes.append("Missed diagnosis" if target else "Appropriate abstention")
            elif not target or claims[0][0] != target[2]:
                notes.append("Incorrect first diagnosis")
            else:
                notes.append("Correct first mechanism")
            info["arms"][a] = claims
            info["outcomes"][a] = {
                "stages": notes,
                "review": row[a]["review"],
                "hits": [h[:4] + [h[5]] for h in hits],
            }
        cases.append(info)
    return {
        "metrics": {a: measure(rows, data["calls"], a) for a in ARMS},
        "cases": cases,
        "retrieval": {
            mode: retrieval(group, mode)
            for group in [rows, diagnostics]
            for mode in group[0]["rankings"]
        },
        "peak": data["peak"],
        "calls": len(data["calls"]),
        "input_tokens": sum(x["usage"]["input_tokens"] for x in data["calls"].values()),
        "output_tokens": sum(
            x["usage"]["output_tokens"] for x in data["calls"].values()
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    summary = report(json.loads(args.results.read_text(encoding="utf8")))
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8")
    print(summary["calls"], summary["peak"])
    for k, v in summary["metrics"].items():
        print(k, v["top1"], v["top3"], v["coverage"])
