"""One writer per audit. API threads only submit decisions to the worker."""

import asyncio
from queue import Full, Queue
from time import monotonic, process_time
from typing import TYPE_CHECKING, Any

from ..audit.evidence import finish
from ..models.operations import attribute
from ..models.provider import Adapter
from ..scout.models import now
from ..watson.engine import investigate
from .contracts import (
    Assignment,
    Control,
    Event,
    EventKind,
    Proposal,
    Settings,
    State,
    validate_proposal,
)
from .evidence import Index
from .provider import propose
from .registry import PlanningInput, ToolInput, ToolOutput, registry

if TYPE_CHECKING:
    from ..audit.engine import Run

OPEN = {"queued", "waiting", "approval", "running"}


def recover(report: dict) -> dict:
    m = report.get("mission")
    if m and report["status"] == "interrupted":
        m["paused"] = False
        m["resources"].update(active=0, reserved_mib=0)
        for t in m["tasks"]:
            if t["state"] in OPEN:
                t.update(
                    state="interrupted",
                    decision="Worker lost. Review before a fresh run.",
                )
                m["events"].append(
                    Event(
                        sequence=len(m["events"]) + 1,
                        at=now(),
                        elapsed_ms=report["duration"],
                        kind="interrupted",
                        task=t["id"],
                        state="interrupted",
                        detail=t["decision"],
                    ).model_dump()
                )
                if t["id"] == "planner":
                    m["provider"]["status"] = "interrupted"
    return report


class Mission:
    def __init__(self, run: "Run", settings: Settings):
        self.run = run
        self.settings = settings
        self.tasks = registry.compile(run.groups, settings, run.spec.seconds)
        self.rows = {
            t.id: [r for r in group if r["status"] == "queued"]
            for t, group in zip(self.tasks, run.groups, strict=True)
        }
        self.outputs: dict[str, dict] = {}
        self.index = Index(run.report)
        self.initial_dependencies = {t.id: list(t.dependencies) for t in self.tasks}
        for group, t in zip(run.groups, self.tasks, strict=True):
            self.outputs_for_skips(group, t)
        self.controls: Queue[Control] = Queue(maxsize=32)
        self.events: list[dict] = []
        self.active: dict[str, asyncio.Task] = {}
        self.started: dict[str, float] = {}
        self.stopping: dict[str, str] = {}
        self.paused = False
        self.peak = 0
        self.reserved_peak = 0
        self.count = 0
        self.cpu = process_time()
        self.brief: list[str] = []
        self.planning_provider: Adapter | None = None
        self.watson_provider: Adapter | None = None
        self.progress: dict[str, Any] = {"status": "disabled"}
        self.plan: Proposal | None = None
        self.planner: Assignment | None = None
        if c := settings.inference:
            self.progress.update(
                kind=c.kind,
                status="pending",
                limits=c.model_dump(exclude={"model", "share", "external", "kind"}),
            )
            self.planner = Assignment(
                id="planner",
                agents=["planner"],
                capability="prioritize",
                objective="Propose priorities within approved scope",
                profile="",
                phase="planning",
                dependencies=[],
                priority=11,
                timeout=min(c.timeout, settings.timeout, run.spec.seconds - 2),
                memory_mib=128,
                browser=False,
                approval="scope",
                inputs=list(self.index.records),
            )
        self.watson: Assignment | None = None
        if settings.watson:
            agent = registry.agents["watson"]
            deps = [task.id for task in self.tasks]
            self.initial_dependencies["watson"] = deps
            self.watson = Assignment(
                id="watson",
                agents=["watson"],
                capability=agent.capability,
                objective=agent.description,
                profile="",
                phase="investigation",
                dependencies=deps,
                priority=0,
                timeout=min(agent.timeout, settings.timeout, run.spec.seconds),
                memory_mib=agent.memory_mib,
                browser=False,
                approval="scope",
            )
        for t in self.all_tasks():
            self.emit(t, "task_created", t.objective)
            self.emit(t, "agent_assigned", ", ".join(t.agents))
            if t.state == "skipped":
                self.emit(t, "task_skipped", t.decision)

    def outputs_for_skips(self, group: list[dict], t: Assignment) -> None:
        for row in group:
            if row["status"] in {"unsupported", "skipped"}:
                self.outputs.setdefault(t.id, {})[registry.modules[row["module"]]] = (
                    ToolOutput(
                        status=row["status"], evidence=[], findings=[]
                    ).model_dump()
                )

    def all_tasks(self):
        tasks = [self.planner, *self.tasks] if self.planner else list(self.tasks)
        if self.watson:
            tasks.append(self.watson)
        return tasks

    def emit(
        self, t: Assignment, kind: EventKind, detail: str, refs: list[str] | None = None
    ):
        elapsed = (
            round((monotonic() - self.run.started) * 1000) if self.run.started else 0
        )
        self.events.append(
            Event(
                sequence=len(self.events) + 1,
                at=now(),
                elapsed_ms=elapsed,
                kind=kind,
                task=t.id,
                state=t.state,
                detail=detail,
                evidence=refs or [],
            ).model_dump()
        )

    def transition(self, t: Assignment, state: State, kind: EventKind, detail: str):
        t.state = state
        t.decision = detail
        self.emit(t, kind, detail)

    def reserved(self) -> int:
        return sum(t.memory_mib for t in self.all_tasks() if t.id in self.active)

    def snapshot(self) -> dict:
        return {
            "policy": self.settings.model_dump(exclude={"inference", "watson"}),
            "paused": self.paused,
            "tasks": [t.model_dump() for t in self.all_tasks()],
            "initial_dependencies": self.initial_dependencies,
            "events": self.events.copy(),
            "outputs": self.outputs.copy(),
            "evidence": self.index.snapshot(),
            "brief": self.brief,
            "provider": self.progress.copy(),
            "proposal": self.plan.model_dump() if self.plan else None,
            "resources": {
                "active": len(self.active),
                "peak": self.peak,
                "reserved_mib": self.reserved(),
                "peak_reserved_mib": self.reserved_peak,
                "started": self.count,
                "process_cpu_ms": round((process_time() - self.cpu) * 1000),
            },
        }

    def submit(self, control: Control) -> bool:
        if self.run.stop.is_set() or self.run.report["status"] not in {
            "queued",
            "running",
        }:
            return False
        if control.action in {"pause", "resume"}:
            if control.task or self.paused == (control.action == "pause"):
                return False
        elif not any(
            t.id == control.task
            and (
                t.state in OPEN
                if control.action == "cancel-task"
                else t.state == "approval"
            )
            for t in self.all_tasks()
        ):
            return False
        try:
            self.controls.put_nowait(control)
        except Full:
            return False
        return True

    def fallback(self, t: Assignment, why: str):
        self.progress["status"] = "fallback"
        self.emit(t, "fallback", why + ". Using deterministic order")

    def halt(self, t: Assignment, reason: str):
        if t.id in self.active:
            self.stopping.setdefault(t.id, reason)
            return
        for row in self.rows.get(t.id, []):
            finish(row, "skipped", reason)
        if reason in {"cancelled", "Rejected by operator"}:
            self.transition(t, "cancelled", "task_cancelled", reason)
        else:
            self.transition(t, "skipped", "task_skipped", reason)
        if t is self.planner:
            self.fallback(t, reason)

    def commands(self, deadline: float):
        for _ in range(self.controls.qsize()):
            control = self.controls.get()
            action = control.action
            if action in {"pause", "resume"}:
                if self.paused == (action == "pause"):
                    continue
                self.paused = action == "pause"
                self.emit(
                    self.all_tasks()[0],
                    "paused" if self.paused else "resumed",
                    "Dispatch " + action,
                )
                continue
            t = next(t for t in self.all_tasks() if t.id == control.task)
            if t.state not in OPEN:
                continue
            if action == "cancel-task":
                self.halt(t, "cancelled")
            elif t.state == "approval":
                if action == "reject":
                    self.emit(t, "rejected", "Declined by operator")
                    self.halt(t, "Rejected by operator")
                elif t is self.planner:
                    assert self.plan and t is not None
                    try:
                        updated = validate_proposal(
                            self.plan,
                            self.tasks,
                            set(t.inputs),
                            int(deadline - monotonic()),
                        )
                        self.check_resources(updated)
                    except ValueError:
                        self.halt(t, "Proposal no longer fits scope or budget")
                    else:
                        self.tasks = updated
                        self.progress["status"] = "approved"
                        self.emit(
                            t, "approved", "Operator accepted validated priorities"
                        )
                        self.transition(
                            t, "completed", "task_completed", "Applied reviewed plan"
                        )
                else:
                    t.review = False
                    self.transition(t, "queued", "approved", "Operator approved task")

    def check_resources(self, tasks: list[Assignment]):
        if self.count + sum(
            t.state == "queued" for t in tasks
        ) > self.settings.max_tasks or any(
            t.memory_mib > self.settings.memory_mib
            for t in tasks
            if t.state == "queued"
        ):
            raise ValueError("Insufficient reservations")

    async def invoke(self, t: Assignment, deadline: float):
        if t is self.planner:
            config = self.settings.inference
            assert config
            data = PlanningInput(
                capabilities=[
                    item.capability for item in self.tasks if item.state == "queued"
                ],
                evidence=t.inputs,
            )
            self.check_resources(self.tasks)
            return await propose(
                config,
                self.tasks,
                [self.index.records[i] for i in data.evidence],
                int(deadline - monotonic()),
                self.progress,
                self.planning_provider,
            )
        if t is self.watson:
            assert self.settings.watson
            options = self.settings.watson.model_copy(deep=True)
            if options.inference:
                # Reserve time to validate and save a deterministic fallback.
                available = min(t.timeout, deadline - monotonic()) - 0.3
                options.inference.timeout = min(
                    options.inference.timeout, max(0, int(available))
                )
            result = await investigate(
                {**self.run.report, "mission": self.snapshot()},
                options,
                self.watson_provider,
            )
            attribute(result, self.watson_provider)
            return result
        data_in = ToolInput(
            audit_id=self.run.report["id"],
            profile=t.profile,
            phase=t.phase,
            evidence=t.inputs,
        )
        rows = self.rows[t.id]
        if any(
            r["profile"] != data_in.profile or r["phase"] != data_in.phase for r in rows
        ):
            raise ValueError("Adapter scope mismatch")
        await self.run.perform(rows)
        return None

    def dispatch(self, deadline: float):
        lookup = {t.id: t for t in self.tasks}
        planning = self.planner and self.planner.state in OPEN
        ready = (
            [self.planner]
            if planning
            else sorted(self.tasks, key=lambda t: -t.priority)
        )
        if self.watson and not planning:
            ready.append(self.watson)
        for t in ready:
            if not t or t.state not in {"queued", "waiting"}:
                continue
            deps = [lookup[d] for d in t.dependencies]
            if t is not self.watson and any(
                d.state not in OPEN | {"completed"} for d in deps
            ):
                self.halt(t, "Prerequisite incomplete")
                continue
            if (
                t.memory_mib > self.settings.memory_mib
                or self.count >= self.settings.max_tasks
            ):
                self.halt(t, "Reservation or task budget exhausted")
                continue
            if any(d.state in OPEN for d in deps):
                if t.state != "waiting":
                    self.transition(
                        t,
                        "waiting",
                        "dependency_waiting",
                        "Waiting for " + ", ".join(t.dependencies),
                    )
                continue
            if t.review:
                self.transition(
                    t, "approval", "approval_required", "Review before dispatch"
                )
                continue
            if (
                len(self.active) >= self.settings.parallel
                or self.reserved() + t.memory_mib > self.settings.memory_mib
                or t.browser
                and any(b.browser and b.id in self.active for b in self.tasks)
            ):
                continue
            if self.run.stop.is_set() or monotonic() >= deadline:
                return
            if t.browser:
                self.run.child = None
            if t is self.planner:
                if (
                    self.count + 1 + sum(i.state == "queued" for i in self.tasks)
                    > self.settings.max_tasks
                ):
                    self.halt(
                        t, "Reserving remaining task starts for deterministic checks"
                    )
                    continue
                self.progress["status"] = "requesting"
            elif t is self.watson:
                t.inputs = [i for d in deps for i in d.outputs]
            else:
                t.inputs = list(
                    dict.fromkeys(
                        [*t.inputs, "e1", *(i for d in deps for i in d.outputs[:3])]
                    )
                )[:24]
                for row in self.rows[t.id]:
                    row["status"] = "running"
            t.attempts += 1
            self.count += 1
            self.started[t.id] = monotonic()
            self.active[t.id] = asyncio.create_task(self.invoke(t, deadline))
            self.peak = max(self.peak, len(self.active))
            self.reserved_peak = max(self.reserved_peak, self.reserved())
            self.transition(
                t,
                "running",
                "execution_started",
                f"Attempt {t.attempts} · {t.timeout}s limit",
            )

    def settle(self, t: Assignment, deadline: float):
        task = self.active.pop(t.id)
        reason = self.stopping.pop(t.id, "")
        elapsed = round((monotonic() - self.started[t.id]) * 1000)
        t.duration_ms += elapsed
        try:
            result = task.result()
            if t is self.watson and not reason:
                self.run.report["investigations"] = [result.model_dump()]
                t.outputs = [
                    self.index.add(
                        "watson",
                        "investigation",
                        result.confidence,
                        "proposed",
                        self.index.base + "#/investigations/0",
                        t.inputs,
                    )
                ]
                if result.usage.fallback:
                    self.emit(t, "fallback", result.usage.fallback)
                self.emit(t, "evidence_collected", "Investigation saved", t.outputs)
                self.transition(t, "completed", "task_completed", result.confidence)
                return
            if t is self.planner and not reason:
                validate_proposal(
                    result, self.tasks, set(t.inputs), int(deadline - monotonic())
                )
                self.check_resources(self.tasks)
                self.plan = result
                self.progress["status"] = "awaiting review"
                t.outputs = [
                    self.index.add(
                        "planner",
                        "plan",
                        "Validated priorities awaiting review",
                        "proposed",
                        self.index.base + "#/mission/proposal",
                        t.inputs,
                    )
                ]
                self.emit(t, "evidence_collected", "Validated proposal", t.outputs)
                self.transition(
                    t,
                    "approval",
                    "approval_required",
                    "Review priorities and time limits",
                )
                return
        except asyncio.CancelledError:
            reason = reason or "cancelled"
        except Exception as exc:  # noqa: BLE001 - isolate each tool and suppress raw errors
            if (
                not reason
                and isinstance(exc, OSError)
                and t.attempts <= t.retries
                and self.count < self.settings.max_tasks
            ):
                for row in self.rows[t.id]:
                    row["status"] = "queued"
                self.transition(t, "queued", "retry", "Transient read error")
                return
            reason = reason or (
                "Provider unavailable or invalid proposal"
                if t is self.planner
                else "Inspection failed. Check inputs and runtime."
            )
        if t is self.planner:
            self.fallback(t, reason)
        elif t is not self.watson:
            rows = self.rows[t.id]
            for row in rows:
                row["duration"] = t.duration_ms
                if reason or row["status"] == "running":
                    finish(row, "inconclusive", reason or "No result returned")
            self.outputs.setdefault(t.id, {}).update(self.index.collect(t, rows))
            self.emit(
                t, "evidence_collected", "Recorded engine observations", t.outputs
            )
            findings = sum(len(r["findings"]) for r in rows)
            if findings:
                self.emit(
                    t, "finding_generated", f"{findings} findings recorded", t.outputs
                )
            if not reason and all(r["status"] == "tested" for r in rows):
                self.transition(
                    t, "completed", "task_completed", f"Tested · {findings} findings"
                )
                return
        if reason == "cancelled":
            self.transition(t, "cancelled", "task_cancelled", reason)
        else:
            self.transition(t, "failed", "task_failed", reason or "Incomplete evidence")

    async def execute(self, deadline: float, expired: bool):
        reason = ""
        saved = -1
        checkpoint = 0.0
        while any(t.state in OPEN for t in self.all_tasks()):
            if self.run.stop.is_set() or expired or monotonic() >= deadline:
                reason = "cancelled" if self.run.stop.is_set() else "budget exhausted"
            if not reason:
                self.commands(deadline)
            for t in self.all_tasks():
                if reason and t.state in OPEN:
                    self.halt(t, reason)
                if t.id not in self.active:
                    continue
                task = self.active[t.id]
                if monotonic() - self.started[t.id] >= t.timeout:
                    self.stopping.setdefault(t.id, "Task timed out")
                if task.done():
                    self.settle(t, deadline)
                elif t.id in self.stopping:
                    if task.cancelling():
                        continue
                    if t.browser:
                        self.run.interrupt(task)
                    else:
                        task.cancel()
            if not reason and not self.paused:
                self.dispatch(deadline)
            if not any(t.state in OPEN for t in self.all_tasks()):
                break
            if saved != len(self.events) or monotonic() - checkpoint > 1:
                self.run.checkpoint()
                saved = len(self.events)
                checkpoint = monotonic()
            if self.active:
                await asyncio.wait(
                    self.active.values(),
                    timeout=0.06,
                    return_when=asyncio.FIRST_COMPLETED,
                )
            else:
                await asyncio.sleep(0.06)
        if self.settings.mode == "prepare":
            self.brief = [
                r.id
                for r in sorted(
                    self.index.records.values(),
                    key=lambda r: [
                        "confirmed",
                        "incomplete",
                        "warning",
                        "observed",
                        "proposed",
                    ].index(r.reliability),
                )
            ][:12]
        self.paused = False
        self.run.report["status"] = reason or (
            "complete"
            if all(r["status"] == "tested" for r in self.run.report["areas"])
            else "partial"
        )
        self.run.checkpoint()
