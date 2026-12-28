"""Offline scoring. The evaluation runner never imports the key."""

import argparse
import json
from pathlib import Path
from statistics import mean

from oracle import KEY


def ratio(n, d):
    return [n, d, round(n / d, 4) if d else None]


def score(data):
    rows = data["rows"]
    if set(rows) != {str(i + 1) for i in range(len(KEY))}:
        raise ValueError("Partial run. Finish all cases before scoring.")
    metrics = {}
    for arm in "ABCDE":
        top = three = answerable = abstain = unknown = alarms = healthy = (
            unsupported
        ) = total = correct = refs = lost = gained = 0
        file_rr = []
        symbol_rr = []
        file_counts = [0, 0, 0]
        symbol_counts = [0, 0, 0]
        latency = []
        search = []
        inputs = outputs = calls = 0
        for i, key in enumerate(KEY, 1):
            case = rows[str(i)]
            predictions = case[arm]["claims"]
            causes = [h[0] for h in predictions]
            sources = case["D" if arm == "E" else arm]
            if arm != "A":
                usage = sources["usage"]
                if (
                    usage["calls"] != 1
                    or not usage["output_tokens"]
                    or not usage["input_tokens"]
                ):
                    raise ValueError("Missing model usage")
                inputs += usage["input_tokens"]
                outputs += usage["output_tokens"]
                calls += usage["calls"]
                latency.append(usage["latency_ms"])
            if arm in "CDE":
                search.append(sources["ms"])
            if key:
                answerable += 1
                first = key[2] in causes[:1]
                top += first
                three += key[2] in causes[:3]
                baseline = key[2] in [x[0] for x in case["A"]["claims"][:1]]
                lost += baseline and not first
                gained += first and not baseline
                if arm in "CDE":
                    for counts, recip, width in [
                        (file_counts, file_rr, 1),
                        (symbol_counts, symbol_rr, 2),
                    ]:
                        rank = next(
                            (
                                j
                                for j, h in enumerate(sources["hits"], 1)
                                if tuple(h[:width]) == key[:width]
                            ),
                            None,
                        )
                        recip.append(1 / rank if rank else 0)
                        for j, k in enumerate([1, 3, 5]):
                            counts[j] += bool(rank and rank <= k)
            else:
                unknown += 1
                abstain += not predictions
                if 26 <= i <= 28:
                    healthy += 1
                    alarms += bool(predictions)
            for cause, path, name in predictions:
                total += 1
                valid = bool(
                    key
                    and (path, name) == key[:2]
                    and [path, name] in sources.get("hits", [])
                )
                if path is not None:
                    refs += 1
                    correct += valid
                unsupported += (
                    not key
                    or cause != key[2]
                    or (arm in "CDE" and path is not None and not valid)
                    or path == "invalid"
                )
        metrics[arm] = {
            "file_at_1_3_5": file_counts if file_rr else None,
            "function_at_1_3_5": symbol_counts if file_rr else None,
            "file_mrr": round(mean(file_rr), 4) if file_rr else None,
            "function_mrr": round(mean(symbol_rr), 4) if symbol_rr else None,
            "top1": ratio(top, answerable),
            "top3": ratio(three, answerable),
            "correct_citations": ratio(correct, refs),
            "unsupported": ratio(unsupported, total),
            "abstention": ratio(abstain, unknown),
            "healthy_alarms": ratio(alarms, healthy),
            "lost": lost,
            "gained": gained,
            "calls": calls,
            "input_tokens": inputs,
            "output_tokens": outputs,
            "mean_inference_ms": round(mean(latency), 2) if latency else None,
            "mean_retrieval_ms": round(mean(search), 2) if search else None,
        }
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = score(json.loads(args.results.read_text(encoding="utf8")))
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    for name, metrics in report.items():
        print(name, metrics)
