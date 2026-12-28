"""Contracts contain identifiers and policies, never executable model arguments."""

from collections.abc import Iterable
from graphlib import CycleError, TopologicalSorter
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from ..intelligence.contracts import SourceOptions
from ..scout.models import Strict

Id = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")]
Mode = Literal["deterministic", "assisted", "prepare", "custom"]
ProviderKind = Literal["ollama", "compatible"]
State = Literal[
    "queued",
    "waiting",
    "approval",
    "running",
    "completed",
    "failed",
    "cancelled",
    "skipped",
    "interrupted",
]
Approval = Literal["scope", "reviewed"]
EventKind = Literal[
    "task_created",
    "agent_assigned",
    "execution_started",
    "evidence_collected",
    "finding_generated",
    "dependency_waiting",
    "approval_required",
    "task_completed",
    "task_failed",
    "task_cancelled",
    "task_skipped",
    "retry",
    "paused",
    "resumed",
    "approved",
    "rejected",
    "fallback",
    "interrupted",
]


class Connection(Strict):
    kind: ProviderKind = "ollama"
    external: bool = False

    @model_validator(mode="after")
    def consent(self) -> Self:
        if self.kind == "compatible" and not self.external:
            raise ValueError(
                "Approve the configured external endpoint for this request"
            )
        return self


class Inference(Connection):
    model: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
    share: bool = False
    context: int = Field(default=4096, ge=1024, le=8192)
    output: int = Field(default=512, ge=128, le=1536)
    timeout: int = Field(default=45, ge=2, le=120)
    retries: int = Field(default=0, ge=0, le=1)
    stream: bool = True
    cache: bool = False
    model_mib: int = Field(default=4096, ge=512, le=16384)

    @model_validator(mode="after")
    def limits(self) -> Self:
        if not self.share or self.output >= self.context:
            raise ValueError("Approve metadata sharing and reserve input context")
        return self


class InvestigationRequest(Strict):
    strategy: Literal[
        "legacy",
        "deterministic",
        "ai",
        "lexical",
        "structural",
        "hybrid",
        "validated",
        "adaptive",
        "fusion",
    ] = "legacy"
    second_opinion: bool = False
    source: SourceOptions | None = None
    mode: Literal["quick", "standard", "deep"] = "quick"
    findings: list[str] = Field(default_factory=list, max_length=40)
    inference: Inference | None = None

    @model_validator(mode="after")
    def check_mode(self) -> Self:
        if (
            self.strategy != "legacy"
            and self.inference
            and self.inference.kind != "ollama"
        ):
            raise ValueError("Evaluation strategies are local only")
        if self.strategy == "deterministic" and self.inference:
            raise ValueError("Deterministic strategy has no provider")
        if self.strategy == "ai" and (self.source or not self.inference):
            raise ValueError("AI-only requires inference without a source index")
        if (
            self.strategy in {"lexical", "structural", "hybrid", "fusion"}
            and not self.source
        ):
            raise ValueError("Choose a registered index for retrieval")
        if self.second_opinion and (
            self.strategy not in {"adaptive", "validated"}
            or not self.inference
            or not self.source
            or self.inference.retries
        ):
            raise ValueError(
                "Blind review requires local source inference with retries disabled"
            )
        if self.source:
            if self.source.share and not self.inference:
                raise ValueError("Source sharing requires a configured model")
            if self.inference and (
                not self.source.share
                or self.inference.kind == "compatible"
                and not self.source.external
            ):
                raise ValueError("Review sharing of source excerpts separately")
        if self.mode == "quick" and self.inference:
            raise ValueError("Quick mode is deterministic")
        if len(set(self.findings)) != len(self.findings):
            raise ValueError("Duplicate selection")
        return self


class Control(Strict):
    action: Literal["pause", "resume", "cancel-task", "approve", "reject"]
    task: Id | None = None


class Override(Strict):
    id: Id
    after: list[Id] = Field(default_factory=list, max_length=12)
    priority: int = Field(default=5, ge=0, le=10)
    review: bool = False
    timeout: int | None = Field(default=None, ge=1, le=300)


class Settings(Strict):
    watson: InvestigationRequest | None = None
    mode: Mode = "deterministic"
    parallel: int = Field(default=1, ge=1, le=4)
    memory_mib: int = Field(default=1536, ge=32, le=16384)
    timeout: int = Field(default=300, ge=1, le=300)
    retries: int = Field(default=0, ge=0, le=2)
    max_tasks: int = Field(default=16, ge=1, le=16)
    custom: list[Override] = Field(default_factory=list, max_length=12)
    inference: Inference | None = None

    @model_validator(mode="after")
    def scope(self) -> Self:
        if self.watson and self.watson.findings:
            raise ValueError("Only historical investigations can select findings")
        if (self.mode == "assisted") != bool(self.inference):
            raise ValueError("Only assisted mode can request inference")
        if self.custom and self.mode != "custom":
            raise ValueError("Task overrides require custom mode")
        return self


class ProposalTask(Strict):
    id: Id
    objective: Literal["investigate"]
    capability: Id
    evidence: list[Id] = Field(max_length=12)
    expected_output: Literal["observations"]
    dependencies: list[Id] = Field(max_length=12)
    seconds: int = Field(ge=1, le=300)
    approval: Approval
    completion: Literal["record_evidence"]


class Proposal(Strict):
    tasks: list[ProposalTask] = Field(min_length=1, max_length=12)


class Assignment(Strict):
    id: Id
    agents: list[Id]
    capability: Id
    objective: str
    profile: str
    phase: str
    dependencies: list[Id]
    priority: int
    timeout: int
    memory_mib: int
    browser: bool
    approval: Approval
    review: bool = False
    retries: int = 0
    attempts: int = 0
    state: State = "queued"
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    duration_ms: int = 0
    decision: str = ""


class Event(Strict):
    sequence: int
    at: str
    elapsed_ms: int
    kind: EventKind
    task: str
    state: State
    detail: str
    evidence: list[str] = Field(default_factory=list)


class Evidence(Strict):
    id: Id
    source: Id
    at: str
    project: int | None
    run: str
    type: Literal[
        "source",
        "pipeline",
        "browser",
        "screenshot",
        "trace",
        "contract",
        "visual",
        "performance",
        "environment",
        "history",
        "draft",
        "plan",
        "investigation",
    ]
    summary: str
    reference: str
    reliability: Literal["observed", "confirmed", "warning", "incomplete", "proposed"]
    related: list[str] = Field(default_factory=list)


def unique(items: Iterable[str]) -> list[str]:
    keys = list(items)
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate task or reference")
    return keys


def validate_graph(tasks: list[Assignment]) -> None:
    ids = unique(t.id for t in tasks)
    graph = {t.id: unique(t.dependencies) for t in tasks}
    if any(dep not in ids for deps in graph.values() for dep in deps):
        raise ValueError("Unknown dependency")
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as exc:
        raise ValueError("Circular dependency") from exc


def validate_proposal(
    proposal: Proposal, allowed: list[Assignment], refs: set[str], budget: int
) -> list[Assignment]:
    """Only reprioritize pre-authorized work. Apply atomically after human review."""
    plan = [t.model_copy(deep=True) for t in allowed]
    lookup = {t.id: t for t in plan}
    ids = unique(t.id for t in proposal.tasks)
    if sum(t.seconds for t in proposal.tasks) > budget:
        raise ValueError("Proposed tasks exceed the time budget")
    for index, p in enumerate(proposal.tasks):
        task = lookup.get(p.id)
        if (
            not task
            or task.state != "queued"
            or task.capability != p.capability
            or task.approval != p.approval
            or task.timeout < p.seconds
            or any(
                d not in lookup or lookup[d].state != "queued" for d in p.dependencies
            )
            or not set(task.dependencies) <= set(p.dependencies)
            or not set(unique(p.evidence)) <= refs
        ):
            raise ValueError(
                "Proposal exceeds approved scope or contains unknown evidence"
            )
        task.timeout = p.seconds
        task.dependencies = unique(p.dependencies)
        task.inputs = list(p.evidence)
        task.priority = 20 + len(ids) - index
    validate_graph(plan)
    return plan
