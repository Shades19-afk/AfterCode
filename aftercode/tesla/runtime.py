"""Budgeted discovery and reviewed SCOUT batches."""

import json
import threading
import uuid
from time import monotonic
from urllib.parse import urlsplit

from pydantic import Field

from ..scout.engine import Job
from ..scout.models import Config, Report, Strict, Target
from .discovery import RISK, Interface, Survey
from .planner import Approval, Case, Profile, SemanticPlanner, compile_case


class Settings(Target):
    profiles: list[Profile] = Field(default=["normal"], min_length=1, max_length=6)
    max_pages: int = Field(3, ge=1, le=8)
    max_interactions: int = Field(60, ge=3, le=200)
    budget_s: int = Field(90, ge=5, le=300)
    attempts: int = Field(3, ge=0, le=5)
    timeout_ms: int = Field(2500, ge=300, le=15000)


class Selection(Strict):
    approved: list[Approval] = Field(min_length=1, max_length=30)


def classify(case: Case, r: Report) -> dict:
    failure = next((s for s in r.steps if s.status in ("failed", "error")), None)
    label = "verified"
    message = "Observed the specified conditions."
    if r.status != "passed":
        label = "insufficient"
        message = r.message or "The run could not establish the expected outcome."
        if failure and failure.status == "failed":
            blocked = any(e.kind == "blocked" for e in r.events)
            if (
                blocked
                or failure.action == "assert_absent"
                or failure.actual == "Ambiguous locator"
            ):
                message = "Blocked resources, ambiguous locator or initial state prevent a reliable verdict."
            elif case.heuristic:
                label = "suspicious"
                message = {
                    "observe": "No visible response observed. A background effect may still have occurred.",
                    "focus": "No standard focus indicator detected. Check custom focus styles.",
                    "feedback": "No visible live-region feedback. Check native validation and recovery guidance.",
                    "loading": "A loading indicator outlasted the observation window.",
                }.get(case.kind, "Expected interface signal was not observed.")
            elif failure.action.startswith("assert") or failure.action == "load":
                label = "confirmed"
                message = f"{failure.expected} · {failure.actual}"
                if (
                    case.kind == "persistence"
                    and failure.action == "assert_text"
                    and any(
                        s.action == "refresh" and s.status == "passed" for s in r.steps
                    )
                ):
                    message = "Success was visible, but the expected saved data disappeared after reload or revisit."
                elif case.kind == "recovery":
                    message = "The approved recovery outcome was missing after retry."
                elif case.kind in ("repeat", "repeat_submit"):
                    message = "Repeated activation violated the expected result. Check for duplicate effects."
            else:
                message = "The planned action could not complete. Check the locator and page state."
    signals = [
        f"{e.kind} · {e.message}"
        for e in r.events
        if e.kind in ("exception", "network", "blocked", "console error")
    ]
    return {
        "run": r.id,
        "status": r.status,
        "duration": r.duration_ms,
        "classification": label,
        "message": message,
        "step": failure.id if failure else "",
        "signals": signals[:6],
        "screenshot": failure.screenshot if failure else "",
        "observed": [
            {"action": s.action, "url": s.url, "status": s.status}
            for s in r.steps
            if s.status not in ("pending", "skipped")
        ],
    }


def consistency(attempts: list[dict]) -> str:
    if len(attempts) < 2:
        return "inconclusive"
    original, *others = attempts
    if any(r["status"] == "error" for r in others):
        return "infrastructure failure"
    if any(
        r["status"] not in ("passed", "failed")
        or (
            r["status"] == "failed"
            and (
                r["step"] != original["step"]
                or r["classification"] != original["classification"]
            )
        )
        for r in others
    ):
        return "inconclusive"
    hits = sum(r["status"] == "failed" for r in others)
    if not hits:
        return "not reproduced"
    return "consistently reproducible" if hits == len(others) else "intermittent"


class Campaign:
    def __init__(self, settings: Settings):
        if RISK.search(urlsplit(settings.url).path.replace("-", " ")):
            raise ValueError("Choose a non-destructive application entry point")
        self.id = uuid.uuid4().hex
        self.settings = settings
        self.pages: list[Interface] = []
        self.cases: list[Case] = []
        self.selected: list[tuple[Case, Approval]] = []
        self.results: dict[str, dict] = {}
        self.tested: set[str] = set()
        self.baselines: list[dict] = []
        self.paused = threading.Event()
        self.stop = threading.Event()
        self.child: Job | None = None
        self.phase = "queued"
        self.notice = ""
        self.spent = 0
        self.started = 0.0
        self.elapsed = 0
        self.busy = True

    def prepare(self, selection: Selection) -> None:
        if self.busy:
            raise ValueError("Wait for the current operation")
        if len({a.id for a in selection.approved}) != len(selection.approved):
            raise ValueError("Approve each workflow once")
        picked = []
        for a in selection.approved:
            case = self.resolve(a)
            if not a.disposable:
                raise ValueError(
                    "Confirm an authorized disposable target for each workflow"
                )
            picked.append((case, a))
        self.selected = picked
        self.spent = 0
        self.elapsed = 0
        self.notice = ""
        self.phase = "queued"
        self.paused.clear()
        self.stop.clear()
        self.busy = True

    def resolve(self, a: Approval) -> Case:
        for case in self.cases:
            if case.id == a.id:
                return compile_case(case, a)
        raise ValueError("Unknown workflow")

    def snapshot(self) -> dict:
        controls = [e for p in self.pages for e in p.controls]
        eligible = {i for case in self.cases for i in case.elements}
        current = json.loads(self.child.snapshot) if self.child else None
        return {
            "id": self.id,
            "phase": self.phase,
            "busy": self.busy,
            "notice": self.notice,
            "settings": self.settings,
            "paused": self.paused.is_set(),
            "live": current,
            "pages": self.pages,
            "cases": self.cases,
            "results": dict(self.results),
            "baselines": self.baselines[:],
            "elapsed": int((monotonic() - self.started) * 1000)
            if self.busy and self.started
            else self.elapsed,
            "coverage": {
                "discovered": len(controls),
                "eligible": len(eligible),
                "tested": len(self.tested & eligible),
                "untested": sorted(eligible - self.tested),
                "verified": sum(
                    r["classification"] == "verified" for r in self.results.values()
                ),
                "confirmed": sum(
                    r["classification"] == "confirmed" for r in self.results.values()
                ),
                "review": sum(
                    c.review and c.id not in self.results for c in self.cases
                ),
                "skipped": len(self.cases) - len(self.results),
                "spent": self.spent,
            },
        }

    def budget(self, cost: int) -> int:
        remaining = int(self.settings.budget_s - (monotonic() - self.started))
        if self.stop.is_set():
            return 0
        if self.spent + cost > self.settings.max_interactions or remaining < 3:
            self.notice = "Budget reached. Remaining workflows or repeats were skipped."
            return 0
        self.spent += cost
        return remaining

    async def run_job(self, job: Job) -> Report:
        job.paused = self.paused
        job.stop = self.stop
        self.child = job
        try:
            return await job.execute()
        finally:
            self.child = None

    async def discover(self) -> None:
        queue = [self.settings.url]
        seen: set[str] = set()
        while queue and len(self.baselines) < self.settings.max_pages:
            url = queue.pop(0)
            canonical = url.rstrip("/")
            if canonical in seen:
                continue
            seen.add(canonical)
            mobile = "mobile" in self.settings.profiles
            budget = self.budget(2 if mobile else 1)
            if not budget:
                break
            job = Survey(
                Config(
                    url=url,
                    viewport="both" if mobile else "desktop",
                    timeout_ms=self.settings.timeout_ms,
                    budget_s=budget,
                )
            )
            r = await self.run_job(job)
            self.baselines.append(
                {
                    "url": url,
                    "run": r.id,
                    "status": r.status,
                    "issues": [
                        f"{s.viewport} · {s.action} · {s.actual}"
                        for s in r.steps
                        if s.status in ("warning", "failed", "error", "inconclusive")
                    ],
                }
            )
            view = job.view
            if not view or any(p.url == view.url for p in self.pages):
                continue
            seen.add(view.url.rstrip("/"))
            view.status = r.status
            for i, e in enumerate(view.controls):
                e.id = f"P{len(self.pages) + 1}.{i + 1}"
                if e.href and not e.reason and e.href.rstrip("/") not in seen:
                    queue.append(e.href)
            self.pages.append(view)
            for case in SemanticPlanner().propose(view, self.settings.profiles):
                if len(self.cases) >= 120:
                    self.notice = "Limited to 120 proposals."
                    break
                case.id = f"T{len(self.cases) + 1}"
                self.cases.append(case)

    async def evaluate(self) -> None:
        for case, a in self.selected:
            attempts: list[dict] = []
            repeats = self.settings.attempts if a.repeat else 0
            for _ in range(1 + repeats):
                budget = self.budget(1 + len(case.scenario.steps))
                if not budget:
                    return
                job = Job(
                    Config(
                        url=case.scenario.url,
                        scenario=case.scenario,
                        viewport="mobile" if case.profile == "mobile" else "desktop",
                        timeout_ms=self.settings.timeout_ms,
                        budget_s=budget,
                    )
                )
                # Repeat eligibility is limited to browser-local state with write requests blocked.
                job.read_only = a.repeat
                report = await self.run_job(job)
                attempts.append(classify(case, report))
                for p in self.pages:
                    for e in p.controls:
                        if e.id in case.elements and any(
                            s.status in ("passed", "failed")
                            and s.locator.endswith(": " + e.name)
                            and not s.action.startswith("assert")
                            for s in report.steps
                        ):
                            self.tested.add(e.id)
                self.results[case.id] = {
                    **attempts[0],
                    "attempts": attempts[:],
                    "consistency": consistency(attempts),
                    "source": case.source,
                    "expected": case.expected,
                }
                if attempts[0]["classification"] not in (
                    "confirmed",
                    "suspicious",
                ) or report.status in ("error", "cancelled"):
                    break

    async def execute(self) -> None:
        self.started = monotonic()
        self.phase = "testing" if self.selected else "discovering"
        try:
            if self.selected:
                await self.evaluate()
            else:
                await self.discover()
            self.phase = (
                "stopped"
                if self.stop.is_set()
                else "review"
                if not self.selected
                else "complete"
            )
        except (OSError, RuntimeError, ValueError, KeyError) as exc:
            self.phase = "error"
            self.notice = f"Could not complete the operation ({type(exc).__name__}). Check the target and execution limits."
        finally:
            self.elapsed = int((monotonic() - self.started) * 1000)
            self.busy = False
