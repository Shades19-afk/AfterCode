"""ORBIT correlates sanitized diagnostics without running project or log commands."""

import re
from datetime import UTC, datetime
from time import monotonic
from typing import Literal

from pydantic import BaseModel, Field

from .ingest import Line, check_budget, ingest
from .rules import RULES, Rule

Role = Literal["primary", "secondary", "warning", "termination", "insufficient"]


class Finding(BaseModel):
    id: str
    rule: str
    role: Role
    severity: Literal["error", "warning"]
    stage: str
    title: str
    technical: str
    cause: str
    file: str | None
    line: int | None
    evidence: list[Line]
    occurrences: int = 1
    solution: str
    verify: str
    confidence: Literal["high", "moderate", "low"]
    justification: str
    related: list[str] = Field(default_factory=list)


class Stage(BaseModel):
    name: str
    status: Literal["observed", "failed", "passed", "warning"] = "observed"


class Report(BaseModel):
    created_at: str
    status: Literal["failed", "success", "inconclusive"]
    summary: str
    stages: list[Stage]
    findings: list[Finding]
    lines: list[Line]


STEPS = {
    "Install": r"\b(?:(?:npm|yarn|pnpm|pip) (?:ci|install)|installing dependencies)\b",
    "Test": r"\b(?:pytest|vitest|running tests|(?:npm|pnpm|yarn) (?:run )?test)\b",
    "Docker": r"docker (?:build|buildx)|^#\d+ \[",
    "Migration": r"\b(?:prisma migrate|alembic upgrade|running migrations)\b",
    "Build": r"\b(?:next build|running build|creating an optimized production build|(?:npm|yarn|pnpm) (?:run )?build|tsc --)\b",
    "Deploy": r"\b(?:deploying|vercel deploy|deployment started)\b",
}
SUCCESS = re.compile(
    r"\b(build|deployment|pipeline|job|tests?) (?:completed successfully|completed in /vercel/output|succeeded|successful|success|passed)\b|process completed with exit code 0\b|^\s*={2,} \d+ passed[^=]*={2,}\s*$",
    re.IGNORECASE,
)
LOCATION = re.compile(
    r"""(?<![\w./\\-])((?:[A-Za-z]:)?[\w./\\@+-]{1,240}\.(?:[mc]?[jt]sx?|py|vue|json|ya?ml|sql|toml)|Dockerfile)(?=$|[(:\s,'"])['"]?(?:(?:[:,(]|, line |,line=)(\d{1,9}))?""",
    re.IGNORECASE,
)
WARN = re.compile(
    r"^(?:npm\s+)?(?:warn(?:ing)?\b|##\[warning\]|::warning\b)", re.IGNORECASE
)


def location(text: str) -> tuple[str | None, int | None]:
    match = LOCATION.search(text)
    if not match:
        return None, None
    if (
        not match[2]
        and not any(c in match[1] for c in "/\\")
        and match[1].lower() in {"next.js", "node.js", "vue.js", "react.js"}
    ):
        return None, None
    return match[1], int(match[2]) if match[2] else None


def classify(text: str) -> tuple[Rule, str] | None:
    if WARN.search(text):
        return next(r for r in RULES if r.kind == "warning"), "warning"
    text = re.sub(
        r"\b(?:0|no) (?:errors?|failures?|failed|warnings?)\b",
        "",
        text,
        flags=re.IGNORECASE,
    )
    for rule in RULES:
        hit = rule.parser.match(text)
        if hit:
            return rule, hit
    return None


def analyze(data: bytes) -> Report:
    start = monotonic()
    lines = ingest(data)
    stages: dict[str, Stage] = {}
    groups: dict[tuple, Finding] = {}
    candidates: list[Finding] = []
    wrappers: list[Finding] = []
    current = "Unknown"
    last_part = 0
    successful: set[int] = set()
    observed: set[int] = set()
    previous: Line | None = None
    for entry in lines:
        check_budget(start)
        text = entry.text
        if entry.part != last_part:
            current = "Unknown"
            last_part = entry.part
            previous = None
        if not text:
            continue
        observed.add(entry.part)
        for name, pattern in STEPS.items():
            if re.search(pattern, text, re.IGNORECASE):
                current = name
                stages.setdefault(name, Stage(name=name))
                successful.discard(entry.part)
                break
        success = SUCCESS.search(text)
        if success:
            name = {
                "build": "Build",
                "deployment": "Deploy",
                "tests": "Test",
                "test": "Test",
                "job": "Pipeline",
                "pipeline": "Pipeline",
            }.get(
                (success[1] or "").lower(), "Test" if "passed" in text else "Pipeline"
            )
            stage = stages.setdefault(name, Stage(name=name))
            if stage.status == "observed":
                stage.status = "passed"
            successful.add(entry.part)
        found = classify(text)
        context = previous
        previous = entry
        if not found:
            continue
        rule, hit = found
        name = rule.stage
        if current != "Unknown" and (
            name in ("Unknown", "Runner")
            or (name == "Build" and current in ("Test", "Docker"))
        ):
            name = current
        stage = stages.setdefault(name, Stage(name=name))
        warning = rule.kind == "warning"
        if not warning:
            stage.status = "failed"
        elif stage.status == "observed":
            stage.status = "warning"
        file, number = location(text)
        evidence = [entry]
        if (
            not file
            and context
            and rule.kind == "cause"
            and context.number == entry.number - 1
            and re.match(r"^(?:File |\.?[/\\]|[\w.-]+[/\\]|Dockerfile:)", context.text)
        ):
            file, number = location(context.text)
            if file:
                evidence.insert(0, context)
        key = (
            rule.id,
            name,
            file,
            number,
            re.sub(r"^(?:##\[error\]|error:\s*)", "", text, flags=re.IGNORECASE),
        )
        if key in groups:
            prior = groups[key]
            prior.occurrences += 1
            if len(prior.evidence) < 5:
                prior.evidence.append(entry)
            continue
        if len(groups) >= 200:
            raise ValueError(
                "Over 200 distinct diagnostics. Import a smaller failed step."
            )
        specific = rule.kind == "cause"
        item = Finding(
            id=f"ORB-{len(groups) + 1:03}",
            rule=rule.id,
            role="warning"
            if warning
            else "termination"
            if rule.kind == "termination"
            else "secondary"
            if specific
            else "insufficient",
            severity="warning" if warning else "error",
            stage=name,
            title=rule.title,
            technical=rule.explanation,
            cause=rule.cause,
            file=file,
            line=number,
            evidence=evidence,
            solution=rule.solution,
            verify=rule.verify,
            confidence="high"
            if specific and file and number
            else "moderate"
            if specific
            else "low",
            justification=f"Matched “{hit}”"
            + (" with a source location." if file and number else " in the log.")
            if specific
            else "This signal alone cannot establish the cause.",
        )
        groups[key] = item
        if specific:
            candidates.append(item)
        elif rule.kind in ("wrapper", "termination"):
            wrappers.append(item)
    findings = list(groups.values())
    primary = None
    if candidates:
        # Prefer an explicit failure over a test summary. Break ties by log order.
        primary = min(candidates, key=lambda f: f.rule == "tests.failed")
        primary.role = "primary"
        findings.remove(primary)
        findings.insert(0, primary)
    for wrapper in wrappers:
        end = wrapper.evidence[0]
        prior_causes = [
            f
            for f in candidates
            if any(e.part == end.part and e.number < end.number for e in f.evidence)
        ]
        parent = prior_causes[-1] if prior_causes else None
        if wrapper.role != "termination":
            # Compilers often print "Failed to compile" before the actual diagnostic.
            nearby = [
                f
                for f in candidates
                if f.stage == wrapper.stage
                and f.evidence[0].part == end.part
                and abs(f.evidence[0].number - end.number) <= 12
            ]
            if nearby:
                parent = min(
                    nearby, key=lambda f: abs(f.evidence[0].number - end.number)
                )
        if parent:
            wrapper.related.append(parent.id)
            parent.related.append(wrapper.id)
            if wrapper.role != "termination":
                wrapper.role = "secondary"
    failed = any(f.severity == "error" for f in findings)
    success_only = not failed and successful == observed
    return Report(
        created_at=datetime.now(UTC).isoformat(),
        status="failed" if failed else "success" if success_only else "inconclusive",
        summary=primary.title
        if primary
        else "Success reported in the supplied log"
        if success_only
        else "Insufficient evidence to identify a cause",
        stages=list(stages.values()),
        findings=findings,
        lines=lines,
    )


def render(report: Report) -> str:
    rows = [f"{report.status.upper()} | {report.summary}"]
    for item in report.findings:
        rows.append(
            f"{item.id} {item.role} [{item.stage}] {item.title} ({item.confidence})"
        )
        rows.extend(f"  {e.part}:L{e.number} {e.text}" for e in item.evidence)
        rows.extend([item.cause, "Try: " + item.solution, "Verify: " + item.verify])
    return "\n".join(rows)
