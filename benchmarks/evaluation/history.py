"""Read-only reconstruction of decisions retained by the two published studies."""

import json
import re
import runpy
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from aftercode.intelligence.reason import CHECKS, compact
from aftercode.intelligence.syntax import parse
from aftercode.watson.models import Claim
from aftercode.watson.reasoning import family, validate


def read(folder, name):
    return json.loads((folder / name).read_text(encoding="utf8"))


def replay(study):
    old = study == "6B"
    folder = HERE.parent / ("watson" if old else "retrieval")
    data = read(folder, "results.json")
    inputs = runpy.run_path(str(folder / "cases.py"))
    keys = runpy.run_path(str(folder / "oracle.py"))["KEY"]
    counts = Counter()
    cases = []
    for i, key in enumerate(keys, 1):
        row = data["rows"][str(i)]
        before, after = ("C", "D") if old else ("D", "E")

        def names(a, row=row):
            return [h["cause"] if old else h[0] for h in row[a]["claims"]]

        target = key[0] if old else key[2] if key else None
        if target in {"healthy", "abstain"}:
            target = None
        answer = names(after)
        stages = []
        if old:
            records = inputs["observations"](i - 1)
            evidence = [f"{r.id} {r.module} {r.code} {r.result}" for r in records]
            fallback = row["C"]["usage"]["fallback"]
            if fallback:
                stages.append("model abstained, local fallback")
        else:
            repo, symptom, module, code, result = inputs["CASES"][i - 1]
            evidence = [f"e1 {module} {code} {result} · {symptom}"]
            fallback = False
            if key:
                for arm in "CD":
                    hits = row[arm]["hits"]
                    rank = hits.index(list(key[:2])) + 1
                    if rank > 1:
                        stages.append(f"{arm} target rank {rank}")
            if row["E"]["protected"]:
                stages.append("specific local lead protected")
        accepted = set()
        rejected = 0
        for proposal in row[before]["claims"]:
            if fallback:
                break
            if old:
                item = Claim(**proposal)
                cause = item.cause
                h = validate(item, records, "fixture", 1, model=True)
                if not h:
                    if not set(item.support) <= {r.id for r in records} or len(
                        item.support
                    ) != len(set(item.support)):
                        reason = "invalid evidence ID"
                    elif not any(
                        family(r)
                        == ("persistence" if cause == "acknowledgement" else cause)
                        and r.id in item.support
                        for r in records
                    ):
                        reason = "no supporting observation"
                    else:
                        reason = "joint evidence"
                else:
                    reason = "conflict" if h.contradictions else ""
            else:
                cause, path, symbol = proposal
                if path == "invalid":
                    reason = "invalid evidence/source alias"
                elif path is None:
                    reason = "missing source"
                elif cause not in CHECKS:
                    reason = "no mechanism check"
                else:
                    body = inputs["FILES"][repo + "/" + path]
                    chunks = parse(path, body.encode())["chunks"]
                    chunk = next(x for x in chunks if x["symbol"] == symbol)
                    text = compact(
                        "\n".join(body.splitlines()[chunk["start"] - 1 : chunk["end"]])
                    )
                    reason = (
                        ""
                        if re.search(CHECKS[cause][0], text, re.IGNORECASE)
                        else "syntax mismatch"
                    )
            if not reason and cause in accepted:
                reason = "duplicate mechanism"
            if reason:
                rejected += 1
            else:
                accepted.add(cause)
            action = reason or (
                "protected fallback"
                if not old and row["E"]["protected"]
                else "accepted"
            )
            counts[action] += 1
            verdict = "correct" if target == cause else "off target"
            stages.append(f"{cause} ({verdict}) → {action}")
        assert rejected == (
            row["D"]["usage"]["rejected"] if old else row["E"]["rejected"]
        ), i
        if not old and not accepted and answer:
            stages.append("local fallback")
        if not answer:
            stages.append(
                "inappropriate abstention" if target else "appropriate abstention"
            )
        elif answer[0] != target:
            stages.append("ranking error" if target in answer else "wrong mechanism")
        if target and target not in names(before):
            stages.append("target absent before validation")
        if target and target in names(before) and target not in answer:
            counts["lost target"] += 1
        if target and target in names(before)[:1] and target not in answer[:1]:
            counts["lost first"] += 1
        if target and target in names("A")[:1] and target not in answer[:1]:
            stages.append("correct local first displaced")
        if target and target in names(before)[:1] and target in answer[:1]:
            counts["kept first"] += 1
        if target and target not in names(before)[:1] and target in answer[:1]:
            counts["gained first"] += 1
        if not old and row["E"]["protected"] and target not in answer[:1]:
            counts["incorrect protection"] += 1
        cases.append(
            {
                "id": i,
                "target": target,
                "evidence": evidence,
                "stages": stages,
                "arms": {a: row[a]["claims"] for a in row},
                "hits": {} if old else row["D"]["hits"],
                "comparison": [
                    ", ".join(names(a)) or "—" for a in ("A", before, after)
                ],
            }
        )
    return {
        "counts": dict(counts),
        "cases": cases,
        "metrics": data["metrics"] if old else read(folder, "metrics.json"),
        "peak": data["peak"],
    }


if __name__ == "__main__":
    report = {study: replay(study) for study in ("6B", "6C")}
    for study, d in report.items():
        print(study, d["counts"])
        assert len(d["cases"]) == 32
    (HERE / "history.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
