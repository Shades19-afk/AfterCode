"""Thresholds trigger investigations. Only explicit budgets produce violations."""

import itertools
from collections import Counter
from statistics import median
from typing import Any

# Title, hypothesis, recommendation and verification target.
GUIDE = {
    "large": (
        "Heavy image",
        "Large encoded payload or excessive resolution",
        "Compare modern encodings at the required dimensions.",
        "image transfer bytes and visual quality",
    ),
    "scale": (
        "Image scaled down",
        "Source exceeds its display width",
        "Serve responsive sizes with srcset and sizes.",
        "intrinsic versus displayed width",
    ),
    "eager": (
        "Distant image loaded",
        "Offscreen media may be competing with the first view",
        "Check initial visibility and try native lazy loading.",
        "initial request count and scroll readiness",
    ),
    "bundle": (
        "Large script",
        "An entry chunk may include rarely used modules",
        "Inspect bundle composition and split optional routes.",
        "script bytes and execution time",
    ),
    "blocking": (
        "Render blocker",
        "A synchronous dependency may delay paint",
        "Inline critical styles or defer independent scripts.",
        "blocking interval and FCP",
    ),
    "api": (
        "Slow API request",
        "Backend work, payload or configured latency may dominate",
        "Trace the matching request locally and inspect query and payload costs.",
        "request duration under identical latency",
    ),
    "duplicate": (
        "Repeated GET",
        "Independent consumers may be fetching the same URL",
        "Check freshness needs and coalesce concurrent reads.",
        "GET count and response freshness",
    ),
    "dom": (
        "Large DOM",
        "Hidden panels or unbounded lists may increase layout work",
        "Virtualize long lists and defer hidden panels.",
        "node count and layout time",
    ),
    "shift": (
        "Unstable layout",
        "Late content may be displacing visible elements",
        "Reserve media and placeholder dimensions and inspect PIXEL captures.",
        "shift timestamps and CLS",
    ),
    "task": (
        "Long main-thread task",
        "Synchronous work may block input or paint",
        "Profile the recorded task and split work across frames.",
        "longest task and input timing",
    ),
    "script": (
        "High script time",
        "Startup or handler work may occupy the main thread",
        "Inspect a CPU profile and defer optional initialization.",
        "CDP script time",
    ),
    "motion": (
        "Expensive animation suspected",
        "Repeated long frames coincide with active animation",
        "Check paint and layout work and test compositor-friendly transforms.",
        "frame gaps with animation enabled and disabled",
    ),
    "memory": (
        "Possible heap retention",
        "Repeated actions may retain objects or delay collection",
        "Compare heap snapshots after GC and check listener cleanup.",
        "retained objects over more cycles",
    ),
    "navigation": (
        "Slow page load",
        "Blocking dependencies or server time may dominate",
        "Inspect TTFB and the last critical dependency.",
        "load time and waterfall",
    ),
    "server": (
        "Late first byte",
        "Document generation or transport may delay startup",
        "Separate local handler time from the configured delay.",
        "document response start",
    ),
    "interaction": (
        "Slow interaction",
        "Locator waits, handler work or rendering may delay feedback",
        "Trace the SCOUT step and inspect event and task overlap.",
        "action latency and browser event duration",
    ),
    "degradation": (
        "Repeated action slowed",
        "Accumulating listeners or growing state may increase work",
        "Profile the same step in the first and last cycle.",
        "per-cycle latency on a reset fixture",
    ),
    "scroll": (
        "Uneven scrolling",
        "Scroll handlers or repaint may miss refresh intervals",
        "Profile the scroll interval and batch layout reads and writes.",
        "scroll frame gaps",
    ),
    "paint": (
        "Late content paint",
        "Critical content may be discovered late",
        "Prioritize the visible element and inspect its dependency chain.",
        "LCP and first paint",
    ),
}


def diagnostics(sample: dict) -> list[dict]:
    m = sample["metrics"]
    issues: list[dict] = []

    def flag(code: str, evidence: str, where: str = "Document", high: bool = False):
        title, cause, fix, check = GUIDE[code]
        issues.append(
            {
                "code": code,
                "title": title,
                "where": where,
                "evidence": evidence,
                "cause": cause,
                "fix": fix,
                "verify": f"Repeat under identical conditions and compare {check}.",
                "severity": "High" if high else "Medium",
                "confidence": "Low"
                if code
                in {"memory", "motion", "eager", "duplicate", "degradation", "scroll"}
                else "Moderate",
            }
        )

    rows = sample["network"]
    counts = Counter(
        r["resource"] for r in rows if r["method"] == "GET" and not r["cached"]
    )
    for r in rows:
        key = r["resource"]
        size = r["bytes"] or 0
        duration = r["duration"]
        if counts[key] > 1:
            flag("duplicate", f"{counts[key]} uncached GETs", key)
            counts[key] = 0
        if r["kind"] == "image":
            if size > 512000:
                flag("large", f"{size} B", key, True)
            if r.get("width") and r["natural"] > max(400, r["width"] * 2):
                flag("scale", f"{r['natural']} px shown at {r['width']} px", key)
            if r.get("below") and size > 64000:
                flag("eager", f"{size} B loaded beyond two viewport heights", key)
        if r["kind"] == "script" and size > 350000:
            flag("bundle", f"{size} B", key, True)
        if r.get("blocking") and duration > 200:
            flag(
                "blocking",
                f"{duration:.1f} ms starting at {r['start']:.1f} ms",
                key,
                True,
            )
        if r["kind"] in {"xhr", "fetch"} and duration > 500:
            flag("api", f"{duration:.1f} ms", key, True)
    for key, limit, code, unit in [
        ("nodes", 1500, "dom", "nodes"),
        ("cls", 0.1, "shift", "CLS"),
        ("script", 400, "script", "ms script"),
        ("load", 2500, "navigation", "ms load"),
        ("ttfb", 800, "server", "ms TTFB"),
        ("lcp", 2500, "paint", "ms LCP"),
    ]:
        if m.get(key, 0) > limit:
            flag(code, f"{m[key]} {unit}", high=code != "dom")
    if m.get("longest", 0) > 150:
        t = max(sample["timeline"]["tasks"], key=lambda t: t[1])
        flag("task", f"{t[1]} ms", f"Main thread at {t[0]:.1f} ms", True)
    gaps = sum(d >= 50 for _, d in sample["timeline"]["frames"])
    if gaps >= 3 and m["animations"]:
        flag(
            "motion",
            f"{gaps} frame gaps ≥50 ms and {m['animations']} active animations",
        )
    if m.get("scrollDrops", 0) >= 4 and m["smooth"] < 90:
        flag("scroll", f"{m['smooth']}% intervals ≤25 ms during scrolling")
    heap = sample["heaps"]
    if (
        len(heap) >= 3
        and heap[-1] - heap[0] > 4_000_000
        and all(a < b for a, b in itertools.pairwise(heap))
    ):
        flag("memory", f"+{heap[-1] - heap[0]} B across {len(heap)} cycles", "JS heap")
    steps = [s for s in sample["steps"] if "latency" in s]
    for i in sorted({s["step"] for s in steps}):
        values = [s["latency"] for s in steps if s["step"] == i]
        if max(values) > 300:
            flag(
                "interaction",
                f"{max(values)} ms to second frame",
                f"SCOUT step {i}",
                True,
            )
        if (
            len(values) >= 3
            and values[-1] > max(values[0] * 1.6, values[0] + 150)
            and values[-1] > values[-2] > values[0]
        ):
            flag("degradation", f"{values} ms", f"SCOUT step {i}")
    return issues


def stats(values: list[float]) -> dict:
    mid = median(values)
    mad = median(abs(v - mid) for v in values)
    return {
        "median": mid,
        "mad": round(mad, 5),
        "n": len(values),
        "low": min(values),
        "high": max(values),
        "outliers": [
            v
            for v in values
            if len(values) >= 3 and abs(v - mid) > max(3 * mad, abs(mid) * 0.1, 1e-5)
        ],
    }


BUDGET_GUIDE = {
    "transfer": (
        "Resource count or large responses may dominate total bytes",
        "Inspect the largest waterfall rows and review compression and lazy loading.",
        "encoded body bytes",
    ),
    "dom": (
        "Parsing or synchronous scripts may delay DOM readiness",
        "Inspect blocking dependencies and defer independent work.",
        "DOMContentLoaded",
    ),
    **{
        k: GUIDE[code][1:]
        for k, code in {
            "api": "api",
            "load": "navigation",
            "fcp": "paint",
            "lcp": "paint",
            "ttfb": "server",
            "javascript": "bundle",
            "cls": "shift",
            "interaction": "interaction",
        }.items()
    },
}


def summarize(group: dict, limits: dict, expected: int):
    valid = [s for s in group["samples"] if s["status"] == "Measured"]
    complete = len(valid) == expected
    group["complete"] = complete
    summary = group["stats"] = {
        k: stats([s["metrics"][k] for s in valid if k in s["metrics"]])
        for k in sorted({key for s in valid for key in s["metrics"]})
    }
    issues: dict[tuple, dict[str, Any]] = {}
    for index, s in enumerate(group["samples"], 1):
        if s["status"] != "Measured":
            continue
        for issue in diagnostics(s):
            key = (issue["code"], issue["where"] if issue["code"] != "task" else "")
            entry = issues.setdefault(key, dict(issue, samples=[]))
            if index not in entry["samples"]:
                entry["samples"].append(index)
    group["warnings"] = sorted(
        issues.values(), key=lambda i: (i["severity"], -len(i["samples"]))
    )
    group["budgets"] = {}
    for k, limit in limits.items():
        result = "Unverified"
        if complete and k in summary and summary[k]["n"] == expected:
            result = "Violation" if summary[k]["median"] > limit else "Within"
        entry_budget: dict = {"limit": limit, "result": result}
        if result == "Violation":
            cause, fix, check = BUDGET_GUIDE[k]
            entry_budget.update(
                severity="High",
                confidence="High",
                median=summary[k]["median"],
                excess=summary[k]["median"] - limit,
                advice=f"{cause}. {fix} Repeat the profile and verify {check} against the limit.",
            )
        group["budgets"][k] = entry_budget


def compare(old: dict, new: dict) -> dict:
    if (
        old["signature"] != new["signature"]
        or not old["complete"]
        or not new["complete"]
    ):
        raise ValueError("Incompatible or incomplete measurements")
    changes = {}
    for k, a in old["stats"].items():
        b = new["stats"].get(k)
        if not b or a["n"] != len(old["samples"]) or b["n"] != len(new["samples"]):
            continue
        before = a["median"]
        delta = b["median"] - before
        floor = (
            0.01
            if k == "cls"
            else 10
            if k in {"interaction", "api", "load", "dom", "fcp", "lcp", "ttfb", "event"}
            else 0
        )
        band = max(floor, abs(before) * 0.05, 3 * (a["mad"] + b["mad"]))
        if min(a["n"], b["n"]) < 3:
            label = "Insufficient repeats"
        elif k in {"animations", "nodes", "requests"}:
            label = "Observed"
        elif abs(delta) <= band:
            label = "Within noise"
        else:
            label = (
                "Regression"
                if (delta > 0) != (k in {"smooth", "hits"})
                else "Improvement"
            )
        changes[k] = {
            "before": before,
            "after": b["median"],
            "delta": round(delta, 5),
            "band": round(band, 5),
            "percent": round(100 * delta / before, 2) if before else None,
            "label": label,
        }

    def keys(g):
        return {
            i["code"] + (" / " + i["where"] if i["code"] != "task" else "")
            for i in g["warnings"]
        }

    return {"metrics": changes, "new": sorted(keys(new) - keys(old))}
