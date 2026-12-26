"""Join anonymous observations to the outcome key only after recording both passes."""

import json
import math
import statistics
from collections import Counter

from .common import OUT, ROOT, verify, write
from .rubric import MATRIX, match


def read(name):
    return json.loads((OUT / name).read_text(encoding="utf8"))


def rate(num, den):
    return round(num / den, 5) if den else None


def outcome(rule, case, raw, override):
    if rule.kind == "baseline":
        r = raw["baseline"]
        item = next(
            (
                s
                for s in r["steps"]
                if s[0].startswith("mobile-") and s[1] == "overflow"
            ),
            None,
        )
        verdict = (
            {"warning": "suspicious", "passed": "verified"}.get(item[2], "insufficient")
            if item
            else "insufficient"
        )
        return [r | {"classification": verdict, "step": "mobile overflow"}]
    if override:
        return override
    return raw["outcomes"].get(case["id"], []) if case else []


def collect():
    truth = json.loads((ROOT / "truth.json").read_text())
    oracle = read("oracle.json")
    rows = []
    for app, rules in MATRIX.items():
        for v in "ab":
            raw = read(f"auto-{app}-{v}.json")
            assisted = read(f"assisted-{app}-{v}.json")
            for i, rule in enumerate(rules, 1):
                bad = truth[app][i - 1] == v
                if oracle[f"{app}-{i}-{v}"] != (not bad):
                    raise ValueError(
                        "Ground truth mismatch. Inspect independent evidence first."
                    )
                case = match(rule, raw["plans"])
                for mode in ["automatic", "assisted"]:
                    override = assisted.get(str(i)) if mode == "assisted" else None
                    trials = outcome(rule, case, raw, override)
                    first = trials[0] if trials else {}
                    repeat = None
                    if len(trials) > 1:
                        repeat = all(
                            t["classification"] == first["classification"]
                            and t["step"] == first["step"]
                            for t in trials[1:]
                        )
                    rows.append(
                        {
                            "app": app,
                            "index": i,
                            "variant": v,
                            "mode": mode,
                            "defective": bad,
                            "title": rule.title,
                            "kind": rule.kind,
                            "proposal": case["id"] if case else None,
                            "review": case["review"] if case else None,
                            "augmented": bool(override),
                            "result": first.get("classification", "skipped"),
                            "ms": first.get("ms"),
                            "run_ids": [x["id"] for x in trials],
                            "same_signal": repeat,
                            "probe": " → ".join(s[1] for s in first.get("steps", []))
                            if rule.kind != "baseline"
                            else "Mobile viewport and document width",
                            "detail": first.get("message", ""),
                        }
                    )
    return rows


def metrics(rows):
    bad = [r for r in rows if r["defective"]]
    healthy = [r for r in rows if not r["defective"]]
    tp = sum(r["result"] == "confirmed" for r in bad)
    fp = sum(r["result"] == "confirmed" for r in healthy)
    fn = len(bad) - tp
    times = sorted(r["ms"] for r in rows if r["ms"] is not None)
    complete = [
        r for r in rows if r["result"] in ("verified", "confirmed", "suspicious")
    ]
    repeats = [r for r in rows if r["same_signal"] is not None]
    candidates = [r for r in rows if r["kind"] != "baseline"]
    return {
        "defective": dict(Counter(r["result"] for r in bad)),
        "healthy": dict(Counter(r["result"] for r in healthy)),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "healthy_no_alarm": len(healthy) - fp,
        "precision": rate(tp, tp + fp),
        "recall": rate(tp, len(bad)),
        "f1": rate(2 * tp, 2 * tp + fp + fn),
        "false_alarm_rate": rate(fp, len(healthy)),
        "miss_rate": rate(fn, len(bad)),
        "completed_healthy": sum(not r["defective"] for r in complete),
        "completed": len(complete),
        "completion_rate": rate(len(complete), len(rows)),
        "skipped": sum(r["result"] == "skipped" for r in rows),
        "inconclusive": sum(r["result"] == "insufficient" for r in rows),
        "scenario_targets": len(candidates),
        "proposals": sum(bool(r["proposal"]) for r in candidates),
        "inferred": sum(r["review"] is False for r in candidates),
        "automatic_generation_rate": rate(
            sum(r["review"] is False for r in candidates), len(candidates)
        ),
        "augmented": sum(r["augmented"] for r in candidates),
        "repeated": len(repeats),
        "consistent": sum(r["same_signal"] for r in repeats),
        "reproduction_rate": rate(sum(r["same_signal"] for r in repeats), len(repeats)),
        "latency_n": len(times),
        "median_ms": statistics.median(times) if times else None,
        "p95_ms": times[math.ceil(0.95 * len(times)) - 1] if times else None,
    }


def explain(row):
    rule = MATRIX[row["app"]][row["index"] - 1]
    stage, why = rule.stage, rule.why
    need = (
        "Yes"
        if rule.expect
        or row["index"] == 5
        and row["app"] == "console"
        or stage == "discovery"
        else "Deadline or layout policy"
    )
    if row["app"] == "tasks" and row["index"] == 2 and row["augmented"]:
        stage = "execution"
        why = "The first insertion moved the button. The coordinate double-click produced one activation. Separate locator clicks produce two entries."
        need = "Already supplied"
    probe = row["probe"] or (
        "Draft withheld for review"
        if row["proposal"]
        else "Survey only. No matching scenario"
    )
    return f"| {row['app']} {row['index']} · {row['title']} | {row['result']} | {probe} | {stage} | {need} | {why} |"


def main():
    verify()
    rows = collect()
    write(OUT / "cases.json", rows)
    report = {}
    misses = [
        "# Missed confirmations by workflow",
        "",
        "Only confirmed verdicts count as detections. A verified probe can miss a broken business outcome. The probe column omits the initial page load.",
        "",
    ]
    for mode in ("automatic", "assisted"):
        subset = [r for r in rows if r["mode"] == mode]
        report[mode] = metrics(subset)
        report[mode]["by_app"] = {
            app: metrics([r for r in subset if r["app"] == app]) for app in MATRIX
        }
        print(mode, {k: v for k, v in report[mode].items() if k != "by_app"})
        misses.extend(
            [
                "## " + mode.title(),
                "",
                "| Workflow | Verdict | Probe | Limitation | Extra rule needed | Why missed |",
                "|---|---|---|---|---|---|",
            ]
        )
        misses.extend(
            explain(r) for r in subset if r["defective"] and r["result"] != "confirmed"
        )
        misses.append("")
    write(OUT / "metrics.json", report)
    (OUT / "misses.md").write_text("\n".join(misses), encoding="utf8")


if __name__ == "__main__":
    main()
