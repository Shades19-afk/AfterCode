from typing import Final, Literal

from pydantic import ConfigDict, Field, model_validator

from ..scout.models import Strict

Category = Literal[
    "calculation",
    "filter",
    "ordering",
    "async",
    "props",
    "persistence",
    "loading",
    "transformation",
    "event",
    "validation",
    "layout",
    "response",
    "recovery",
    "binding",
]
Eligibility = Literal[
    "Eligible for proposal",
    "Requires developer clarification",
    "Requires additional evidence",
    "Unsupported repair",
    "Stale investigation",
]
AUTOMATIC: Final = "Ineligible for automatic repair"


class Objective(Strict):
    project: int = Field(gt=0)
    category: Category
    path: str = Field(default="", max_length=400)
    symbol: str = Field(default="", max_length=128)
    run: str = Field(default="", pattern=r"^[a-zA-Z0-9_-]{0,64}$")
    investigation: str = Field(default="", pattern=r"^[a-zA-Z0-9_-]{0,64}$")
    observed: str = Field(max_length=300)
    expected: str = Field(max_length=300)
    regression: str = Field(max_length=300)
    context: bool = True
    window: int = Field(default=4096, ge=2048, le=4096)
    output: int = Field(default=512, ge=128, le=1024)


class Generate(Strict):
    objective: Objective
    approval: str = Field(pattern=r"^[a-f0-9]{64}$")
    share: bool
    prepare: bool
    alternatives: int = Field(default=1, ge=1, le=2)
    retries: int = Field(default=1, ge=0, le=1)

    @model_validator(mode="after")
    def consent(self):
        if not self.share or not self.prepare:
            raise ValueError("Review the model request and isolated copies first")
        return self


class Region(Strict):
    path: str
    symbol: str
    start: int
    end: int
    revision: str


class Plan(Strict):
    eligibility: Eligibility
    reason: str
    automatic: Literal["Ineligible for automatic repair"] = AUTOMATIC
    target: Region | None = None
    approval: str = ""
    evidence: list[str] = Field(default_factory=list)
    related: list[str] = Field(default_factory=list)
    tests: list[str] = Field(default_factory=list)
    imports: list[str] = Field(default_factory=list)
    shared: list[str] = Field(default_factory=list)
    metadata: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)


class Replacement(Strict):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=False)
    before: str = Field(min_length=1, max_length=2400)
    after: str = Field(min_length=1, max_length=2400)


class Snapshot(Strict):
    path: str
    sha256: str


class JudgeInput(Strict):
    workspace: str
    originals: list[Snapshot]
    proposed: list[Snapshot]
    failure: str
    evidence: list[str]
    tests: list[str]
    required_checks: list[str]
    acceptance: str
    integrity: list[str]
    execution_allowed: Literal[False] = False
    verified: Literal[False] = False


class Attempt(Strict):
    calls: int = 0
    provider_failures: int = 0
    latency_ms: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    structured: bool = False
    applicable: bool = False
    syntax: bool = False
    reason: str = ""


class Proposal(Strict):
    id: str = Field(pattern=r"^[a-f0-9]{32}$")
    at: str
    project: int
    run: str
    investigation: str
    category: Category
    target: Region
    evidence: list[str]
    explanation: str
    observed: str
    expected: str
    regression: str
    context: bool
    shared: list[str]
    window: int
    output: int
    risk: str
    uncertainty: str
    state: Literal["Rejected", "Awaiting verification", "Verification unavailable"]
    stages: list[str]
    reason: str = ""
    attempts: list[Attempt]
    regenerations: int
    model: str = "qwen3.5:4b"
    handoff: JudgeInput | None = None
    available: bool = False
    proposed_end: int = 0
    automatic: Literal["Ineligible for automatic repair"] = AUTOMATIC


class CandidateView(Strict):
    proposal: Proposal
    replacement: Replacement
    diff: str
    stale: bool
    original: str
    proposed: str


class Generation(Strict):
    agent: Literal["forge"] = "forge"
    candidates: list[Proposal]


class Rejection(Strict):
    reason: Literal[
        "Wrong behavior",
        "Unrelated change",
        "Too risky",
        "Missing evidence",
        "Prefer another candidate",
    ]
