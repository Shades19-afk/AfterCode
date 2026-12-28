"""Project audit snapshots only. No dereferencing user-provided links or files."""

import re
from urllib.parse import urlsplit

from ..bolt.models import digest
from ..intelligence.search import hints
from ..nexus import Rule
from ..scout.models import Report
from .models import Observation


def capture(row: dict, report: Report, rule: Rule | None):
    """Keep only correlation keys from ephemeral browser evidence."""
    if row["phase"] == "workflow":
        row["workflow"] = report.id
    if rule and row["module"] == "Nexus":
        row["component"] = digest(rule.target)[:12]
        for finding in row["findings"]:
            finding["search_keys"] = hints(
                f"{rule.target} {rule.endpoint} {rule.field} {rule.check}"
            )
        if rule.check == "api_ui":
            row["path"] = digest(rule.endpoint)[:16]
        if report.steps:
            row["observed_at"] = report.steps[-1].at
        return
    events = []
    for event in report.events:
        if event.kind not in {"network", "exception"}:
            continue
        match = re.fullmatch(
            r"(HTTP [45]\d\d|Request failed) (https?://\S+)", event.message
        )
        path = ""
        if match:
            try:
                raw = urlsplit(match[2]).path
                if raw and len(raw) < 256 and "[" not in raw:
                    path = digest(raw)[:16]
            except ValueError:
                pass
        condition = match[1] if match else event.kind
        events.append(
            {
                "code": event.kind,
                "condition": condition,
                "at": event.at,
                "location": event.step,
                "path": path,
                "signature": digest(event.message)[:16],
                "search_keys": hints(event.message),
            }
        )
        if len(events) >= 32:
            break
    row["signals"] = events
    for f in row["findings"]:
        step = next((s for s in report.steps if s.id == f["location"]), None)
        if step:
            f["observed_at"] = step.at
            f["search_keys"] = hints(f"{step.locator} {step.expected} {step.actual}")
            if step.locator:
                f["component"] = digest(step.locator)[:12]


def normalize(report: dict, aliases: dict[str, str] | None = None) -> list[Observation]:
    records = []
    run = report["id"]
    project = report["project"]
    index = {
        e["id"]: e
        for e in report.get("mission", {}).get("evidence", [])
        if e["run"] == run and e["project"] == project
    }
    for i, row in enumerate(report["areas"]):
        module = row["module"]
        ref = row.get("reference", f"/api/audits/{run}#/areas/{i}")
        prefix = f"a{i}"
        parent = row.get("atlas_id", prefix)
        # Older ATLAS reports have ordered, scoped references but no inline IDs.
        legacy = [
            e
            for e in index.values()
            if e["reference"] == ref
            and e["type"] not in {"history", "screenshot", "trace"}
        ]
        if "atlas_id" not in row:
            parent = next(
                (
                    e["id"]
                    for e in legacy
                    if e["summary"].startswith(module + " · " + row["status"] + " · ")
                ),
                prefix,
            )
        original = [
            e
            for e in legacy
            if e["related"][:1] == [parent]
            and e["reliability"] in {"confirmed", "warning"}
        ]
        common = {
            "run": run,
            "project": project,
            "module": module,
            "reference": ref,
            "profile": row["profile"],
            "phase": row["phase"],
            "workflow": row.get(
                "workflow",
                ref.rsplit("/", 1)[-1]
                if row["phase"] == "workflow" and ref.startswith("/api/scout/runs/")
                else "",
            ),
        }

        def record(
            key,
            code,
            level,
            condition,
            when="",
            result="failure",
            parent=parent,
            common=common,
            capture="",
            **extra,
        ):
            entry = index.get(key, index.get(parent, {}))
            artifacts = [
                e["reference"]
                for e in index.values()
                if e["type"] == "screenshot"
                and (key in e["related"] or parent in e["related"])
            ][:4]
            if capture and capture not in artifacts:
                artifacts.insert(0, capture)
            records.append(
                Observation(
                    **common,
                    id=key,
                    code=code,
                    reliability=level,
                    condition=condition[:220],
                    at=when or entry.get("at", report["started"]),
                    clock="observed" if when else "indexed" if entry else "audit start",
                    artifacts=artifacts,
                    result=result,
                    **extra,
                )
            )

        tested = row["status"] == "tested"
        for j, f in enumerate(row["findings"]):
            code = f["code"]
            key = f.get("atlas_id", f"{prefix}f{j}")
            if (
                j < len(original)
                and original[j]["summary"] == (f["title"] + " · " + f["detail"])[:220]
            ):
                key = original[j]["id"]
            if aliases is not None:
                aliases[f"{prefix}f{j}"] = key
            budget = (
                re.fullmatch(r"([\d.]+) > ([\d.]+)", f["detail"])
                if module == "BOLT" and code.startswith("budget-")
                else None
            )
            timing = (
                re.match(r"(\d+(?:\.\d+)?) ms\b", f["detail"])
                if module == "BOLT"
                else None
            )
            record(
                key,
                code,
                f["level"],
                f["detail"],
                f.get("observed_at") or row.get("observed_at"),
                "failure" if tested else "missing",
                location=f.get("source") or f["location"],
                fingerprint=f["fingerprint"],
                capture=f.get("capture", ""),
                component=f.get(
                    "component",
                    row.get(
                        "component",
                        f["location"]
                        if module == "PIXEL"
                        else code[7:]
                        if budget
                        else "",
                    ),
                ),
                path=row.get("path", ""),
                stage=f.get("stage", ""),
                role=f.get("role", ""),
                occurrences=f.get("occurrences", 1),
                metric=code[7:] if budget else "ms" if timing else "",
                value=float(budget[1])
                if budget
                else float(timing[1])
                if timing
                else None,
            )
        for j, check in enumerate(row.get("sample_checks", [])):
            if check["value"] <= check["limit"]:
                metric = check["metric"]
                record(
                    f"{prefix}c{j}",
                    "budget-" + metric,
                    "observed",
                    f"Sample {check['sample']} within limit · {check['value']} ≤ {check['limit']}",
                    result="pass",
                    component=metric,
                    metric=metric,
                    value=float(check["value"]),
                )
        for j, event in enumerate(row.get("signals", [])):
            record(
                f"{prefix}s{j}",
                event["code"],
                "observed",
                event["condition"],
                event["at"],
                "failure" if tested else "missing",
                location=event["location"],
                path=event["path"],
                signature=event["signature"],
            )
        for j, text in enumerate(row["evidence"]):
            if module == "BOLT" and " median " in text:
                match = re.match(r"([\w.-]+) · (\d+(?:\.\d+)?) median ", text)
                if match:
                    mid = next(
                        (
                            k
                            for k, e in index.items()
                            if e["reference"] == ref and e["summary"] == text
                        ),
                        f"{prefix}m{j}",
                    )
                    record(
                        mid,
                        "measurement",
                        "observed",
                        text,
                        result="context",
                        metric=match[1],
                        value=float(match[2]),
                    )
            elif module == "Nexus":
                if text.startswith("Text assertion observed before refresh"):
                    record(
                        f"{prefix}b{j}",
                        "before_refresh",
                        "observed",
                        text,
                        result="context",
                    )
                elif text.startswith("Reviewed ") and " · pass · " in text and tested:
                    record(
                        f"{prefix}p{j}",
                        text.split()[1],
                        "observed",
                        text,
                        row.get("observed_at"),
                        "pass",
                        component=row.get("component", ""),
                        path=row.get("path", ""),
                    )
            elif module == "TESLA" and "generated drafts" in text:
                record(f"{prefix}d{j}", "drafts", "observed", text, result="context")
        if not tested or not row["findings"]:
            record(
                parent,
                "coverage",
                "incomplete" if not tested else "observed",
                row["status"] + " · " + row["note"],
                result="missing" if not tested else "context",
            )
    return records
