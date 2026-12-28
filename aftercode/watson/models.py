from typing import Literal

from pydantic import Field

from ..intelligence.contracts import Citation, Context, Mechanism
from ..scout.models import Strict

Cause = Literal[
    "request",
    "runtime",
    "dependencies",
    "configuration",
    "calculation",
    "persistence",
    "acknowledgement",
    "binding",
    "latency",
    "layout",
    "exception",
    "compilation",
    "ordering",
    "duplicate",
]
Confidence = Literal[
    "Verified by an explicit independent check",
    "Strongly supported",
    "Plausible",
    "Insufficient evidence",
]
Feedback = Literal["useful", "incorrect", "confirmed", "unresolved"]


class Review(Strict):
    feedback: Feedback


class Observation(Strict):
    id: str
    run: str
    project: int | None
    at: str
    clock: Literal["observed", "indexed", "audit start"] = "observed"
    reference: str
    module: str
    code: str
    reliability: Literal["confirmed", "warning", "observed", "incomplete"]
    condition: str
    profile: str = ""
    phase: str = ""
    location: str = ""
    fingerprint: str = ""
    workflow: str = ""
    component: str = ""
    path: str = ""
    signature: str = ""
    stage: str = ""
    role: str = ""
    metric: str = ""
    value: float | None = Field(default=None, allow_inf_nan=False)
    occurrences: int = Field(default=1, ge=1)
    artifacts: list[str] = Field(default_factory=list)
    result: Literal["failure", "pass", "context", "missing"] = "failure"


class Edge(Strict):
    left: str
    right: str
    relation: Literal[
        "dependency", "symptom", "repeat", "contradiction", "context", "sequence"
    ]
    reason: str


class Claim(Strict):
    cause: Cause
    support: list[str] = Field(min_length=1, max_length=5)


class Ranking(Strict):
    hypotheses: list[Claim] = Field(max_length=3)


class Hypothesis(Claim):
    explanation: str
    beginner: str
    location: str
    component: str
    contradictions: list[str]
    missing: list[str]
    alternatives: list[str]
    confidence: Confidence
    verification: list[str]
    inspect: str
    remediation: str
    side_effects: str
    limitations: str
    origin: Literal["deterministic", "model reviewed"]


class Usage(Strict):
    provider: str = "disabled"
    model: str = ""
    calls: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int = 0
    cached: bool = False
    fallback: str = ""
    rejected: int = 0
    included: int = 0


Support = Literal[
    "Directly observed",
    "Deterministically established",
    "Supported inference",
    "Plausible hypothesis",
    "Contradicted",
    "Unsupported",
]
Grade = Literal[
    "Confirmed observation",
    "Strongly supported diagnosis",
    "Likely diagnosis",
    "Investigative hypothesis",
    "Insufficient information",
]


class Assessment(Strict):
    category: Literal["observation", "rule", "source", "proposal"]
    cause: Mechanism | None = None
    evidence: list[str]
    source: Citation | None = None
    observation: str
    contradictions: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)
    support: Support
    confidence: Grade
    reason: str
    verify: str
    retained: bool = False


class Handoff(Strict):
    run: str
    project: int | None
    confirmed: list[str]
    candidate: Mechanism | None
    evidence: list[str]
    ranges: list[Citation]
    contradictions: list[str]
    verification: str
    eligible: Literal[False] = False
    withheld: list[str]


class Decision(Strict):
    strategy: str
    routing: list[str]
    claims: list[Assessment]
    ranking: list[int]
    confidence: Grade
    handoff: Handoff


class Investigation(Strict):
    decision: Decision | None = None
    source: Context | None = None
    id: str
    run: str
    project: int | None
    at: str
    mode: str
    findings: list[str]
    records: list[Observation]
    links: list[Edge]
    unrelated: list[str]
    hypotheses: list[Hypothesis]
    confidence: Confidence
    next_step: str
    gaps: list[str]
    usage: Usage
    duration_ms: int
    feedback: Feedback | None = None
