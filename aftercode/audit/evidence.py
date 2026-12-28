"""Project native observations onto a small, export-safe vocabulary."""

import re
from collections import Counter

from ..bolt.models import digest
from ..scout.models import Report


def area(module: str, profile: str = "", phase: str = "baseline") -> dict:
    return {
        "module": module,
        "profile": profile,
        "phase": phase,
        "status": "queued",
        "note": "",
        "findings": [],
        "evidence": [],
        "duration": 0,
    }


def finish(row: dict, status: str = "tested", note: str = ""):
    row.update(status=status, note=note)


def add(
    row: dict,
    code: str,
    title: str,
    detail: str,
    *,
    level: str = "warning",
    location: str = "",
    advice: str = "",
):
    stable = "" if code == "task" or row["module"] == "Orbit" else location
    key = digest([row["module"], row["profile"], row["phase"], code, stable])
    row["findings"].append(
        {
            "fingerprint": key,
            "module": row["module"],
            "profile": row["profile"],
            "phase": row["phase"],
            "code": code,
            "title": title,
            "detail": detail,
            "location": location,
            "level": level,
            "advice": advice,
        }
    )


def steps(row: dict, report: Report, nexus: bool = False):
    row["reference"] = "/api/scout/runs/" + report.id
    blocked = any(e.kind == "blocked" for e in report.events)
    errors = Counter(
        e.kind for e in report.events if e.kind in {"network", "exception", "blocked"}
    )
    for kind, count in errors.items():
        row["evidence"].append(f"{count} {kind} events")
    if row["phase"] == "workflow" and errors["network"]:
        add(
            row,
            "network",
            "Request failure during workflow",
            f"{errors['network']} network errors",
        )
    unknown = blocked or report.status in {"error", "cancelled", "inconclusive"}
    for i, s in enumerate(report.steps):
        status: str = s.status
        if nexus and i == len(report.steps) - 1 and report.message.startswith("Nexus "):
            status = "completed"
        row["evidence"].append(f"{s.id} · {s.action} · {status} · {s.duration_ms} ms")
        if status in {"error", "inconclusive", "skipped", "pending", "running"}:
            unknown = True
        if status not in {"failed", "warning"}:
            continue
        if s.actual == "Ambiguous locator" or (
            status == "failed"
            and (
                blocked
                or (
                    row["phase"] == "workflow"
                    and not s.action.startswith("assert")
                    and s.action != "load"
                )
            )
        ):
            unknown = True
            continue
        detail = (
            s.actual
            if re.fullmatch(r"(HTTP \d{3}|\d+ (px|detected))", s.actual)
            else "Reviewed condition was not observed"
        )
        add(
            row,
            s.action,
            "SCOUT " + s.action,
            detail,
            level="confirmed"
            if status == "failed" and s.action not in {"assert_page", "assert_absent"}
            else "warning",
            location=s.id,
            advice="Review the failing step and any blocked or failed requests.",
        )
    finish(
        row,
        "inconclusive" if unknown else "tested",
        "Blocked, interrupted or unobserved steps" if unknown else "",
    )


def outcome(row: dict, report: Report, code: str):
    row["reference"] = "/api/scout/runs/" + report.id
    prefix = f"Nexus {code} · "
    blocked = any(e.kind == "blocked" for e in report.events)
    if (
        not report.message.startswith(prefix)
        or blocked
        or report.status in {"error", "cancelled"}
    ):
        finish(row, "inconclusive", "Workflow or observation incomplete")
        return
    result = report.message.removeprefix(prefix).split(" · ", 1)[0]
    row["evidence"].append(f"Reviewed {code} · {result} · {report.steps[-1].id}")
    if result == "fail":
        add(
            row,
            code,
            "Failed " + code + " contract",
            "Observed outcome contradicted the approved rule",
            level="confirmed",
            location=report.steps[-1].id,
            advice="Inspect the saved SCOUT boundary and compare expected and observed state.",
        )
    if (
        code == "persist"
        and result == "fail"
        and any(
            s.action == "assert_text" and s.status == "passed" for s in report.steps
        )
    ):
        row["evidence"].append(
            "Text assertion observed before refresh. Check whether the acknowledgement implied persistence."
        )
    finish(row, "tested" if result in {"pass", "fail"} else "inconclusive")


def visual(row: dict, report: dict):
    row["reference"] = "/api/pixel/" + report["id"]
    if not report["views"]:
        finish(row, "inconclusive", "No visual capture")
        return
    v = report["views"][0]
    row["evidence"].append(
        f"{v['device']} · {len(v['tabs'])} tab stops sampled · {len(v['manual'])} manual checks"
    )
    for issue in v["issues"]:
        box = issue["box"]
        rect = (
            ", ".join(str(round(x)) for x in box.values() if type(x) in (int, float))
            if isinstance(box, dict)
            else ""
        )
        add(
            row,
            issue["code"],
            issue["expected"],
            f"{issue['category']} · {issue['severity']} · {issue['confidence']} confidence · box {rect}",
            level=issue["classification"].lower(),
            location=digest(issue["locator"])[:12],
            advice=issue["correction"],
        )
        row["findings"][-1]["capture"] = issue["screenshot"]
    finish(
        row,
        "tested" if v["status"] == "Complete" else "inconclusive",
        "Review PIXEL manual checks. Reference comparison "
        + ("available" if v.get("diff") else "unavailable"),
    )


def performance(row: dict, report: dict):
    row["reference"] = "/api/bolt/" + report["id"]
    if not report["groups"]:
        finish(row, "inconclusive", "Missing measurements")
        return
    g = report["groups"][0]
    for k, v in g["stats"].items():
        row["evidence"].append(
            f"{k} · {v['median']} median · n={v['n']} · MAD {v['mad']}"
        )
    missing_signals = sorted(
        {signal for sample in g["samples"] for signal in sample.get("unsupported", [])}
    )
    if missing_signals:
        row["evidence"].append("Unsupported · " + ", ".join(missing_signals))
    for issue in g["warnings"]:
        add(
            row,
            issue["code"],
            issue["title"],
            issue["evidence"],
            location=issue["where"],
            advice=issue["fix"],
        )
    for k, b in g["budgets"].items():
        row["evidence"].append(f"{k} ≤ {b['limit']} · {b['result']}")
        if b["result"] == "Violation":
            add(
                row,
                "budget-" + k,
                k + " budget exceeded",
                f"{b['median']} > {b['limit']}",
                level="confirmed",
                advice=b["advice"],
            )
    missing = (
        any(b["result"] == "Unverified" for b in g["budgets"].values())
        or not g["complete"]
        or report["status"] == "Incomplete"
    )
    finish(
        row,
        "inconclusive" if missing else "tested",
        "Missing sample or budget evidence" if missing else "Laboratory observations",
    )


# Each link is a review lead. Retain both findings even for probable duplicates.
PAIRS = [
    ({"SCOUT/overflow"}, {"PIXEL/width"}, "Possible duplicate · horizontal overflow"),
    ({"SCOUT/title"}, {"PIXEL/document-title"}, "Possible duplicate · missing title"),
    (
        {"SCOUT/names", "SCOUT/labels"},
        {"PIXEL/button-name", "PIXEL/label", "PIXEL/select-name"},
        "Related accessible name checks",
    ),
    (
        {"Atlas/Build script", "Atlas/Dependency lock"},
        {"Orbit/*"},
        "Compare build configuration with pipeline diagnostics",
    ),
    (
        {"SCOUT/requests", "SCOUT/network"},
        {"Nexus/*", "SCOUT/assert_text", "SCOUT/assert_visible"},
        "Check whether a request failure preceded the missing outcome",
    ),
    (
        {"BOLT/large", "BOLT/bundle", "BOLT/blocking"},
        {
            "BOLT/navigation",
            "BOLT/paint",
            "BOLT/budget-load",
            "BOLT/budget-lcp",
            "PIXEL/shift",
        },
        "Compare transfer timing with rendering",
    ),
    (
        {"PIXEL/width", "SCOUT/overflow"},
        {
            "PIXEL/clip",
            "PIXEL/overlap",
            "PIXEL/edge",
            "PIXEL/overlay",
            "SCOUT/assert_visible",
        },
        "Inspect layout near the affected control",
    ),
    (
        {"Nexus/persist"},
        {"SCOUT/assert_text", "SCOUT/network", "SCOUT/requests"},
        "Verify the success indication against saved state",
    ),
]


def correlate(areas: list[dict]) -> list[dict]:
    findings = [i for a in areas for i in a["findings"]]
    links = []

    def matches(i, keys):
        return i["module"] + "/" + i["code"] in keys or i["module"] + "/*" in keys

    for left, right, reason in PAIRS:
        a = [i for i in findings if matches(i, left)]
        b = [i for i in findings if matches(i, right)]
        for first in a:
            for second in b:
                if first["profile"] != second["profile"] and all(
                    (first["profile"], second["profile"])
                ):
                    continue
                links.append(
                    {
                        "reason": reason,
                        "from": first["fingerprint"],
                        "to": second["fingerprint"],
                    }
                )
                if len(links) >= 100:
                    return links
    return links
