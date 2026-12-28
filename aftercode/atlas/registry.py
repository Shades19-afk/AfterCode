"""Registry adapters use the Audit Centre's validated execution groups."""

from typing import Literal

from pydantic import BaseModel

from ..forge.models import Generate, Generation
from ..scout.models import Strict
from ..watson.models import Investigation
from .contracts import (
    Assignment,
    Id,
    InvestigationRequest,
    Proposal,
    Settings,
    unique,
    validate_graph,
)


class ToolInput(Strict):
    audit_id: str
    profile: str
    phase: str
    evidence: list[str]


class ToolOutput(Strict):
    status: Literal["tested", "unsupported", "skipped", "inconclusive"]
    evidence: list[str]
    findings: list[str]


class PlanningInput(Strict):
    capabilities: list[Id]
    evidence: list[Id]


class Agent(Strict):
    id: Id
    name: str
    capability: Id
    description: str
    kind: Literal["deterministic", "reasoning", "hybrid"]
    input_schema: dict
    output_schema: dict
    tools: list[str]
    permissions: list[str]
    dependencies: list[str]
    resource: Literal["host", "browser", "inference"]
    memory_mib: int
    timeout: int
    recovery: str


class Registry:
    def __init__(self) -> None:
        self.agents: dict[str, Agent] = {}
        self.modules: dict[str, str] = {}

    def register(self, agent: Agent, module: str = "") -> None:
        if agent.id in self.agents or (module and module in self.modules):
            raise ValueError("Duplicate agent or module")
        self.agents[agent.id] = agent
        if module:
            self.modules[module] = agent.id

    def compile(
        self, groups: list[list[dict]], settings: Settings, seconds: int
    ) -> list[Assignment]:
        tasks: list[Assignment] = []
        for group in groups:
            first = group[0]
            profile = first["profile"]
            workflow = first["phase"] == "workflow"
            agents = [self.agents[self.modules[a["module"]]] for a in group]
            lead = (
                agents[-1]
                if workflow and group[-1]["status"] == "queued"
                else agents[0]
            )
            key = (
                "workflow"
                if workflow
                else ("survey" if lead.id in {"scout", "tesla"} else lead.id)
                + ("-" + profile if profile else "")
            )
            browser = lead.resource == "browser"
            needs = (
                ["survey-desktop"]
                if workflow and any(t.id == "survey-desktop" for t in tasks)
                else []
            )
            runnable = any(a["status"] == "queued" for a in group)
            tasks.append(
                Assignment(
                    id=key,
                    agents=[a.id for a in agents],
                    capability=lead.capability,
                    objective="Verify reviewed workflow"
                    if workflow
                    else " · ".join(a.description for a in agents),
                    profile=profile,
                    phase=first["phase"],
                    dependencies=needs,
                    priority=5,
                    memory_mib=max(a.memory_mib for a in agents),
                    browser=browser,
                    timeout=min(
                        seconds, settings.timeout, max(a.timeout for a in agents)
                    ),
                    approval="reviewed" if workflow else "scope",
                    state="queued" if runnable else "skipped",
                    decision="" if runnable else first["note"],
                    retries=0 if browser else settings.retries,
                )
            )
        overrides = {v.id: v for v in settings.custom}
        if not set(unique(c.id for c in settings.custom)) <= {t.id for t in tasks}:
            raise ValueError("Unknown task override")
        for task in tasks:
            if task.id in overrides:
                item = overrides[task.id]
                task.dependencies = list(
                    dict.fromkeys([*task.dependencies, *unique(item.after)])
                )
                task.priority = item.priority
                task.review = item.review
                if item.timeout:
                    task.timeout = min(task.timeout, item.timeout)
        validate_graph(tasks)
        return tasks


registry = Registry()


def register(
    key: str,
    module: str,
    capability: str,
    description: str,
    tool: str,
    permissions: list[str],
    memory: int,
    resource: Literal["host", "browser", "inference"] = "host",
    dependencies: tuple[str, ...] = (),
    kind: Literal["deterministic", "reasoning", "hybrid"] = "deterministic",
    input_type: type[BaseModel] = ToolInput,
    output_type: type[BaseModel] = ToolOutput,
):
    registry.register(
        Agent(
            id=key,
            name=module or ("ATLAS planner" if key == "planner" else key.upper()),
            capability=capability,
            description=description,
            kind=kind,
            input_schema=input_type.model_json_schema(),
            output_schema=output_type.model_json_schema(),
            tools=[tool],
            permissions=permissions,
            dependencies=list(dependencies),
            resource=resource,
            memory_mib=memory,
            timeout={"browser": 90, "host": 30, "inference": 120}[resource],
            recovery="Withhold invalid changes. Keep originals read-only."
            if key == "forge"
            else "Discard invalid rankings and retain checked local hypotheses."
            if key == "watson"
            else {
                "browser": "Retain partial evidence. Never replay actions automatically.",
                "host": "Bounded read-only retries on transient errors.",
                "inference": "Reject invalid plans and retain deterministic order.",
            }[resource],
        ),
        module,
    )


register(
    "project",
    "Atlas",
    "inspect",
    "Inspect project setup",
    "Atlas.inspect",
    ["project.read"],
    32,
)
register(
    "sherlock",
    "Sherlock",
    "markers",
    "Review source markers",
    "Sherlock.inspect",
    ["project.read"],
    64,
)
register(
    "orbit",
    "Orbit",
    "diagnose",
    "Classify supplied CI diagnostics",
    "Orbit.analyze",
    ["log.read"],
    64,
)
register(
    "scout",
    "SCOUT",
    "observe",
    "Check browser behavior",
    "SCOUT.Job",
    ["loopback.read", "workflow.review if interactive"],
    768,
    "browser",
)
register(
    "tesla",
    "TESLA",
    "draft",
    "Draft workflows without interaction",
    "Survey + SemanticPlanner",
    ["loopback.read"],
    768,
    "browser",
    ("scout",),
)
register(
    "nexus",
    "Nexus",
    "verify",
    "Verify a reviewed business expectation",
    "NexusJob",
    ["workflow.review", "rule.review"],
    768,
    "browser",
    ("scout",),
)
register(
    "pixel",
    "PIXEL",
    "visual",
    "Inspect layout and accessibility",
    "Matrix",
    ["loopback.read", "capture"],
    896,
    "browser",
    ("scout",),
)
register(
    "bolt",
    "BOLT",
    "measure",
    "Measure laboratory performance",
    "Lab",
    ["loopback.read"],
    768,
    "browser",
    ("scout",),
)
register(
    "planner",
    "",
    "prioritize",
    "Propose investigation order",
    "structured chat",
    ["metadata.share", "external.opt-in if compatible"],
    128,
    "inference",
    kind="reasoning",
    input_type=PlanningInput,
    output_type=Proposal,
)
register(
    "forge",
    "",
    "propose",
    "Prepare isolated repair proposals",
    "forge.generate",
    ["audit.read", "index.read", "local-source.share", "candidate.create"],
    128,
    "inference",
    kind="hybrid",
    input_type=Generate,
    output_type=Generation,
)

register(
    "watson",
    "",
    "investigate",
    "Investigate recorded findings",
    "watson.investigate",
    ["audit.read", "metadata.share if assisted", "external.opt-in if compatible"],
    128,
    "inference",
    kind="hybrid",
    input_type=InvestigationRequest,
    output_type=Investigation,
)
