import json
from hashlib import sha256
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, model_validator

from ..scout.models import Scenario, Target

BudgetKey = Literal[
    "load",
    "dom",
    "fcp",
    "lcp",
    "ttfb",
    "cls",
    "transfer",
    "javascript",
    "api",
    "interaction",
]
Limit = Annotated[float, Field(ge=0, le=1e10, allow_inf_nan=False)]
Device = Literal["desktop", "mobile"]


def digest(data: object) -> str:
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


class Project(Target):
    project_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def local(self) -> Self:
        if urlsplit(self.url).hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Performance measurements require a loopback target")
        return self

    @property
    def scope(self) -> str:
        return f"project-{self.project_id}" if self.project_id else digest(self.url)


class Budget(Project):
    limits: dict[BudgetKey, Limit]


class Experiment(Project):
    devices: list[Device] = Field(default=["desktop"], min_length=1, max_length=2)
    samples: int = Field(default=1, ge=1, le=7)
    warm: bool = False
    latency_ms: int = Field(default=0, ge=0, le=500)
    cpu: int = Field(default=1, ge=1, le=6)
    scenario: Scenario | None = None
    cycles: int = Field(default=1, ge=1, le=5)
    approved: bool = False
    repeat: bool = False

    @property
    def count(self) -> int:
        return len(self.devices) * self.samples * (1 + int(self.warm))

    @model_validator(mode="after")
    def review(self) -> Self:
        if self.count > 12 or len(set(self.devices)) != len(self.devices):
            raise ValueError("Select distinct devices and at most 12 navigations")
        if not self.scenario:
            if self.approved or self.cycles != 1:
                raise ValueError("Select a scenario to approve interactions")
        else:
            if not self.approved or self.scenario.url != self.url:
                raise ValueError("Review the exact workflow and approve this target")
            steps = self.scenario.steps
            if len(steps) * self.cycles * self.count > 120:
                raise ValueError("At most 120 total workflow steps")
            if any(
                s.action
                in {
                    "rotate",
                    "screenshot",
                    "network",
                    "interrupt",
                    "refresh",
                    "back",
                    "navigate",
                }
                for s in steps
            ):
                raise ValueError(
                    "Use a single document workflow without capture or simulation steps"
                )
            if any(s.action == "tap" for s in steps) and "desktop" in self.devices:
                raise ValueError("Tap requires mobile")
        actions = (
            [
                s.model_dump_json()
                for s in self.scenario.steps
                if not s.action.startswith("assert") and s.action != "wait"
            ]
            if self.scenario
            else []
        )
        repeated = (
            len(set(actions)) != len(actions)
            or self.count > 1
            or self.cycles > 1
            or bool(
                self.scenario and any(s.action == "double" for s in self.scenario.steps)
            )
        )
        if repeated and not self.repeat:
            raise ValueError("Approve repeated loads and interactions separately")
        return self

    def signature(self, browser: str, device: str, cache: str) -> str:
        return digest(
            [
                1,
                self.scope,
                self.url,
                device,
                cache,
                browser,
                self.cpu,
                self.latency_ms,
                self.cycles,
                [s.model_dump() for s in self.scenario.steps] if self.scenario else [],
            ]
        )
