from typing import Literal

from pydantic import Field

from ..scout.models import Strict


class SourceOptions(Strict):
    project: int = Field(gt=0)
    query: str = Field(default="", max_length=320)
    top_k: int = Field(default=5, ge=1, le=10)
    share: bool = False
    external: bool = False


Mechanism = Literal[
    "calculation",
    "async",
    "persistence",
    "props",
    "transformation",
    "filter",
    "response",
    "loading",
    "ordering",
    "binding",
    "runtime",
    "dependencies",
    "configuration",
    "compilation",
    "request",
    "exception",
    "latency",
    "layout",
    "duplicate",
    "acknowledgement",
]


class Pick(Strict):
    cause: Mechanism
    evidence: int = Field(ge=1, le=12)
    source: int = Field(ge=0, le=10)


class Picks(Strict):
    leads: list[Pick] = Field(max_length=3)


class Citation(Strict):
    project: int
    evidence: str
    path: str
    revision: str
    symbol: str
    start: int
    end: int
    id: str
    reasons: list[str]
    score: float


class Lead(Strict):
    cause: Mechanism
    explanation: str
    check: str
    citation: Citation


class Context(Strict):
    matches: list[Citation] = Field(default_factory=list)
    leads: list[Lead] = Field(default_factory=list)
    disagreements: list[str] = Field(default_factory=list)
    decision: str = ""
    search_ms: float = 0
