import asyncio
import threading
import uuid
from pathlib import Path
from time import monotonic
from typing import Any, cast

from playwright.async_api import Browser

from ..atlas.contracts import Settings
from ..atlas.scheduler import Mission
from ..bolt.engine import Lab
from ..bolt.models import Device, Experiment, Project, digest
from ..bolt.store import budgets
from ..engine import Atlas, Sherlock, root_for
from ..intelligence.search import hints
from ..nexus import NexusJob, Review
from ..orbit import analyze
from ..pixel.engine import Matrix
from ..pixel.models import Audit as Visual
from ..pixel.models import Device as Screen
from ..scout.engine import Job
from ..scout.models import SIZES, Config, now
from ..tesla.discovery import Survey
from ..tesla.planner import SemanticPlanner
from ..watson.evidence import capture as capture_signals
from . import evidence as ev
from . import store
from .models import BROWSER, Audit


def folder(spec: Audit) -> str:
    path = store.resolve(spec.project_id) if spec.project_id else spec.directory
    if not path:
        return ""
    root = root_for(path)
    if any(
        p.lower()
        in {
            ".git",
            ".next",
            "node_modules",
            "__pycache__",
            "out",
            ".venv",
            ".mypy_cache",
            ".ruff_cache",
        }
        for p in root.parts
    ):
        raise ValueError("Select a source folder")
    return str(root)


def plan(spec: Audit, path: str) -> list[list[dict]]:
    groups = []
    modules = spec.selected
    for module in ["Atlas", "Sherlock", "Orbit"]:
        if module in modules:
            row = ev.area(module)
            if module == "Orbit" and not spec.log:
                ev.finish(row, "skipped", "No CI log supplied")
            if module != "Orbit" and not path:
                ev.finish(row, "skipped", "No local folder supplied")
            groups.append([row])
    for device in spec.profiles:
        survey = [ev.area(m, device) for m in ("SCOUT", "TESLA") if m in modules]
        if survey:
            groups.append(survey)
        for m in ["PIXEL", "BOLT"]:
            if m in modules:
                groups.append([ev.area(m, device)])
    workflow = []
    if spec.scenario and "SCOUT" in modules:
        workflow.append(ev.area("SCOUT", "desktop", "workflow"))
    if "Nexus" in modules:
        workflow.append(ev.area("Nexus", "desktop", "workflow"))
        if not spec.rule:
            ev.finish(workflow[-1], "skipped", "No reviewed expectation supplied")
    if workflow:
        if "desktop" not in spec.profiles:
            for row in workflow:
                ev.finish(
                    row, "unsupported", "Reviewed workflows require a desktop profile"
                )
        groups.append(workflow)
    if not spec.url:
        for group in groups:
            for row in group:
                if row["module"] in BROWSER:
                    ev.finish(row, "skipped", "No loopback URL supplied")
    return groups


def inspect(root: str, log: str, row: dict):
    name = row["module"]
    if name == "Orbit":
        report = analyze(log.encode())
        row["evidence"].append(f"{len(report.lines)} lines · {report.status}")
        for issue in report.findings:
            line = issue.evidence[0].number if issue.evidence else None
            ev.add(
                row,
                issue.rule,
                issue.title,
                f"{issue.stage} · {issue.role} · {issue.confidence} confidence · {issue.occurrences} occurrences",
                location=f"log line {line}" if line else "",
                advice=issue.solution,
            )
            finding = row["findings"][-1]
            finding["search_keys"] = hints(" ".join(e.text for e in issue.evidence))
            finding.update(
                stage=issue.stage, role=issue.role, occurrences=issue.occurrences
            )
            if issue.file and issue.line:
                finding["source"] = (
                    "source "
                    + digest(issue.file.removeprefix("./"))[:10]
                    + " line "
                    + str(issue.line)
                )
        ev.finish(
            row,
            "inconclusive" if report.status == "inconclusive" else "tested",
            "Diagnosis from supplied log only",
        )
        return
    inspector = Atlas() if name == "Atlas" else Sherlock()
    state = "tested"
    for event in inspector.inspect(Path(root)):
        row["evidence"].append(f"{event.check} · {event.status} · {event.detail}")
        if event.status in {"warn", "error"}:
            loc = event.location
            if name == "Sherlock":
                file, _, number = loc.rpartition(":")
                loc = "source " + digest(file)[:10] + " line " + number
            ev.add(
                row,
                event.check,
                event.check,
                event.detail,
                location=loc,
                advice=event.action,
            )
        if (
            event.status == "error"
            or event.status == "skip"
            and "Partial" in event.detail
        ):
            state = "inconclusive"
        elif event.status == "skip":
            state = "unsupported"
    ev.finish(row, state)


class AuditLab(Lab):
    async def viewport(self, browser: Browser, size: str) -> None:
        self.can_cancel = True
        try:
            await super().viewport(browser, size)
        finally:
            self.can_cancel = False


class Run:
    def __init__(self, spec: Audit, settings: Settings | None = None):
        if (
            settings
            and settings.watson
            and settings.watson.source
            and settings.watson.source.project != spec.project_id
        ):
            raise ValueError("Source context requires the audited project")
        self.spec = spec
        self.path = folder(spec)
        self.stop = threading.Event()
        self.child: Job | None = None
        self.groups = plan(spec, self.path)
        self.limits = (
            budgets(Project(url=spec.url, project_id=spec.project_id))
            if spec.url and "BOLT" in spec.selected
            else {}
        )
        self.report: dict[str, Any] = {
            "id": uuid.uuid4().hex,
            "started": now(),
            "duration": 0,
            "status": "queued",
            "mode": spec.mode,
            "modules": spec.selected,
            "profiles": spec.profiles,
            "seconds": spec.seconds,
            "samples": spec.samples,
            "project": spec.project_id,
            "scope": digest([spec.identity(self.path), self.limits]),
            "target": digest(spec.url)[:10] if spec.url else None,
            "loads": spec.loads,
            "areas": [row for group in self.groups for row in group],
            "links": [],
        }
        self.started = 0.0
        self.mission = Mission(self, settings or Settings())
        self.report["mission"] = self.mission.snapshot()

    async def perform(self, rows: list[dict]):
        spec = self.spec
        first = rows[0]
        m = first["module"]
        if m not in BROWSER:
            projected = ev.area(m)
            await asyncio.to_thread(inspect, self.path, spec.log, projected)
            first.update(projected)
            return
        device = cast(Device, first["profile"])
        if m == "PIXEL":
            w, h = SIZES[device]
            capture = Matrix(Visual(url=spec.url, devices=[Screen(width=w, height=h)]))
            self.child = capture
            await capture.execute()
            ev.visual(first, capture.report)
        elif m == "BOLT":
            lab = AuditLab(
                Experiment(
                    url=spec.url,
                    devices=[device],
                    samples=spec.samples,
                    repeat=spec.repeat,
                ),
                self.limits,
            )
            self.child = lab
            await lab.execute()
            ev.performance(first, lab.report)
            if lab.report["groups"]:
                group = lab.report["groups"][0]
                first["sample_checks"] = [
                    {
                        "metric": metric,
                        "sample": n,
                        "value": sample["metrics"][metric],
                        "limit": budget["limit"],
                    }
                    for metric, budget in group["budgets"].items()
                    if budget["result"] == "Violation"
                    for n, sample in enumerate(group["samples"], 1)
                    if sample["status"] == "Measured" and metric in sample["metrics"]
                ]
                for finding, warning in zip(
                    first["findings"], group["warnings"], strict=False
                ):
                    finding["occurrences"] = len(warning["samples"])
        elif first["phase"] == "workflow":
            assert spec.scenario is not None and spec.approved
            job: Job
            if spec.rule:
                job = NexusJob(
                    Review(
                        scenario=spec.scenario,
                        rule=spec.rule,
                        approved=True,
                        project_id=spec.project_id,
                    )
                )
            else:
                job = Job(
                    Config(
                        url=spec.url,
                        viewport="desktop",
                        scenario=spec.scenario,
                        project_id=spec.project_id,
                    )
                )
            self.child = job
            report = await job.execute()
            for row in rows:
                if row["module"] == "Nexus" and spec.rule:
                    ev.outcome(row, report, spec.rule.check)
                else:
                    ev.steps(row, report, bool(spec.rule))
                capture_signals(row, report, spec.rule)
        else:
            config = Config(url=spec.url, viewport=device)
            survey = (
                Survey(config) if any(r["module"] == "TESLA" for r in rows) else None
            )
            self.child = survey or Job(config)
            report = await self.child.execute()
            for row in rows:
                if row["module"] == "SCOUT":
                    ev.steps(row, report)
                    capture_signals(row, report, None)
                elif survey and survey.view and report.status in {"passed", "failed"}:
                    view = survey.view
                    for n, control in enumerate(view.controls):
                        control.id = f"P1.{n + 1}"
                    drafts = SemanticPlanner().propose(
                        view,
                        ["mobile"] if device == "mobile" else ["normal", "keyboard"],
                    )[:120]
                    row["reference"] = "/api/scout/runs/" + report.id
                    row["evidence"].append(
                        f"{len(view.controls)} controls · {len(drafts)} generated drafts · 0 executed"
                    )
                    row["drafts"] = [
                        {
                            "kind": d.kind,
                            "profile": d.profile,
                            "actions": [s.action for s in d.scenario.steps],
                            "review": d.review,
                        }
                        for d in drafts
                    ]
                    if view.warnings:
                        ev.add(
                            row,
                            "navigation",
                            "Link clarity",
                            f"{len(view.warnings)} discovery warnings",
                            advice="Review the links in Auto Test",
                        )
                    partial = view.truncated or any(
                        e.kind == "blocked" for e in report.events
                    )
                    ev.finish(
                        row,
                        "inconclusive" if partial else "tested",
                        "Partial discovery"
                        if partial
                        else "Read-only generation. Use Auto Test for workflow review.",
                    )
                else:
                    ev.finish(row, "inconclusive", "Discovery unavailable")

    def interrupt(self, task: asyncio.Task) -> bool:
        child = self.child
        if child is None:
            task.cancel()
            return True
        child.stop.set()
        if isinstance(child, (Matrix, AuditLab)) and child.can_cancel:
            task.cancel()
            return True
        # SCOUT handles cooperative cancellation at its own boundaries.
        return False

    def checkpoint(self):
        r = self.report
        r["duration"] = round((monotonic() - self.started) * 1000)
        r["links"] = ev.correlate(r["areas"])
        r["mission"] = self.mission.snapshot()
        store.save(r)

    async def execute(self):
        self.started = monotonic()
        deadline = self.started + self.spec.seconds
        self.report["status"] = "running"
        await self.mission.execute(deadline, monotonic() >= deadline)
