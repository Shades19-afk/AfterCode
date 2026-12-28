"""Join immutable observations to independently verified outcomes after execution."""

import json
import sys
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median

from apps import NAMES
from lock import HERE, verify

ORDER = ["Atlas", "Sherlock", "Orbit", "SCOUT", "TESLA", "Nexus", "PIXEL", "BOLT"]
MAPPING = [
    [
        ("Reservation increments once", "Nexus/count_delta"),
        ("Reschedule survives reload", "Nexus/persist"),
        ("UTC conversion", "SCOUT/assert_text"),
        ("Mobile appointment overflow", "SCOUT/overflow PIXEL/width"),
        ("Unnamed help button", "PIXEL/button-name SCOUT/names"),
        ("Capacity latency", "BOLT/api"),
        ("Notice displacement", "BOLT/shift"),
        ("Build entry point missing", "Atlas/Build_script Orbit/build.script"),
        ("Hours destination", "TESLA/navigation"),
        ("Malformed capacity response", "SCOUT/exceptions"),
    ],
    [
        ("Mileage formula", "Nexus/subtotal"),
        ("Numeric expense sort", "Nexus/sort"),
        ("Negative claim validation", "SCOUT/assert_text"),
        ("Receipt contrast", "PIXEL/color-contrast"),
        ("Missing cost label", "PIXEL/label SCOUT/labels"),
        ("Duplicate exchange rates", "BOLT/duplicate"),
        ("Excess ledger script", "BOLT/bundle"),
        ("Absent lockfile", "Atlas/Dependency_lock"),
        ("CI compilation error", "Orbit/typescript.compile"),
        ("Tax calculation stub", "Sherlock/Possible_unfinished_work"),
    ],
    [
        ("Exact warehouse membership", "Nexus/filter"),
        ("Move intended part", "Nexus/update"),
        ("Empty bin dispatch disabled", "SCOUT/assert_state"),
        ("Rack plan alternative", "PIXEL/image-alt"),
        ("Scanner touch size", "PIXEL/touch"),
        ("Wasteful plan dimensions", "BOLT/scale"),
        ("Startup blocking work", "BOLT/task"),
        ("Stock service agreement", "Nexus/api_ui"),
        ("Conflicting package locks", "Atlas/Dependency_lock"),
        ("Missing environment variable", "Orbit/config.environment"),
    ],
    [
        ("Queue creates one item", "Nexus/create"),
        ("Extraction deadline", "Nexus/eventually"),
        ("Correct preview file", "SCOUT/assert_text"),
        ("Keyboard reachability", "PIXEL/tab"),
        ("Reduced motion", "PIXEL/motion"),
        ("Oversized cover transfer", "BOLT/large"),
        ("Render-blocking sheet", "BOLT/blocking"),
        ("Dependency resolution failure", "Orbit/deps.conflict"),
        ("Placeholder test script", "Atlas/Test_script"),
        ("Missing export format label", "PIXEL/select-name SCOUT/labels"),
    ],
]


def times(values):
    seq = sorted(values)
    return (
        {
            "n": len(seq),
            "median_ms": median(seq),
            "p95_ms": seq[ceil(len(seq) * 0.95) - 1],
        }
        if seq
        else None
    )


def extract(app, n, blocks):
    title, keys = MAPPING[app][n - 1]
    allowed = {
        k.replace("_", " ") if k.startswith(("Atlas/", "Sherlock/")) else k
        for k in keys.split()
    }
    engines = {k.split("/")[0] for k in allowed}
    state = {}
    matches = {}
    for block in blocks:
        job = block["jobs"].get("0" if block["arm"] == "A" else str(n))
        if not job:
            continue
        for area in job["areas"]:
            m = area["module"]
            phase = "workflow" if n <= 3 or (app == 2 and n == 8) else "baseline"
            if m not in engines or phase != area["phase"]:
                continue
            if area["status"] == "tested":
                state[m] = "tested"
                for signal in area["signals"]:
                    key = m + "/" + signal["code"]
                    if key in allowed:
                        matches[key] = signal["level"]
            elif area["status"] in {"running", "inconclusive"}:
                state.setdefault(m, "inconclusive")
    return {"name": title, "states": state, "matches": matches}


def classify(row, modules, inclusive):
    results = sorted(
        (k, v)
        for k, v in row["matches"].items()
        if k.split("/")[0] in modules and (inclusive or v == "confirmed")
    )
    states = [v for k, v in row["states"].items() if k in modules]
    return (
        "tested" if "tested" in states else "inconclusive" if states else "skipped",
        results,
    )


def measure(rows, modules, inclusive):
    signals = set()
    counts = Counter()
    missed = []
    false = []
    for r in rows:
        state, hits = classify(r["first"], modules, inclusive)
        repeat = classify(r["second"], modules, inclusive)
        counts[state] += 1
        counts["same"] += (state, hits) == repeat
        if hits:
            counts["repeated"] += repeat == ("tested", hits)
        if r["defect"]:
            if hits:
                signals.add(r["key"])
            else:
                missed.append(r["key"])
        elif hits:
            false.append(r["key"])
        elif state == "tested":
            counts["tn"] += 1
        if state != "tested":
            counts[state + ("_defective" if r["defect"] else "_healthy")] += 1
    tp, fp, fn = len(signals), len(false), len(missed)
    assert tp + fn == 40 and len(rows) == 80
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": counts["tn"],
        "precision": round(tp / (tp + fp), 4) if tp + fp else None,
        "recall": tp / 40,
        "f1": round(2 * tp / (2 * tp + fp + fn), 4),
        "coverage": counts["tested"] / 80,
        **{
            k: counts[k]
            for k in [
                "tested",
                "skipped",
                "inconclusive",
                "skipped_healthy",
                "skipped_defective",
                "inconclusive_healthy",
                "inconclusive_defective",
                "same",
                "repeated",
            ]
        },
        "positive_attempts": tp + fp,
        "misses": missed,
        "false_alarms": false,
        "detected": sorted(signals),
    }


def score(dest):
    verify()

    def read(p):
        return json.loads((dest / p).read_text(encoding="utf8"))

    oracle = read("oracle.json")
    assert len(oracle) == 80 and all(x["observed"] == x["assigned"] for x in oracle)
    blocks = {}
    for p in sorted(dest.glob("[AB]-*-*-*.json")):
        x = read(p)
        blocks[x["arm"], x["app"], x["side"], x["attempt"]] = x
    assert len(blocks) == 32
    cases = {}
    output = {}
    for name, arms in [("A", "A"), ("B", "B"), ("C", "AB")]:
        rows = []
        elapsed = []
        peaks = []
        stages = {m: [] for m in ORDER}
        for app, label in enumerate(NAMES):
            for side in [0, 1]:
                first = [blocks[a, label, side, 1] for a in arms]
                second = [blocks[a, label, side, 2] for a in arms]
                elapsed.append(sum(b["ms"] for b in first))
                peaks.extend(b["peak_mib"] for b in first if b["peak_mib"] is not None)
                for b in first:
                    for job in b["jobs"].values():
                        for area in job["areas"]:
                            if area["status"] in {"tested", "inconclusive"}:
                                stages[area["module"]].append(area["ms"])
                for n in range(1, 11):
                    truth = next(
                        r["observed"]
                        for r in oracle
                        if r["app"] == label and r["side"] == side and r["case"] == n
                    )
                    rows.append(
                        {
                            "key": f"{label}-{n}",
                            "side": side,
                            "defect": truth,
                            "first": extract(app, n, first),
                            "second": extract(app, n, second),
                        }
                    )
        cases[name] = rows
        out = output[name] = {
            "time": times(elapsed),
            "peak_mib": max(peaks) if peaks else None,
        }
        for label_mode, inclusive in [("confirmed", False), ("inclusive", True)]:
            out[label_mode] = measure(rows, ORDER, inclusive)
            if name != "C":
                continue
            seen: set[str] = set()
            for m in ORDER:
                individual = measure(rows, [m], inclusive)
                other = measure(rows, set(ORDER) - {m}, inclusive)
                own = set(individual["detected"])
                individual.update(
                    incremental=sorted(own - seen),
                    exclusive=sorted(own - set(other["detected"])),
                    time=times(stages[m]),
                )
                seen.update(own)
                output.setdefault("D", {}).setdefault(m, {})[label_mode] = individual
        print(
            name,
            out["time"],
            out["peak_mib"],
            out["confirmed"]["tp"],
            out["inclusive"]["tp"],
        )
    for filename, payload in [("cases", cases), ("metrics", output)]:
        (dest / (filename + ".json")).write_text(
            json.dumps(payload, indent=1) + "\n", encoding="utf8"
        )
    return output


if __name__ == "__main__":
    score(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "replay")
