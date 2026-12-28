from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, model_validator

from ..bolt.models import Device, Project, digest
from ..nexus import Review, Rule
from ..scout.models import Scenario, Strict
from ..tesla.discovery import RISK

Module = Literal[
    "Atlas", "Sherlock", "Orbit", "SCOUT", "TESLA", "Nexus", "PIXEL", "BOLT"
]
DEFAULTS: dict[str, list[Module]] = {
    "Quick": ["Atlas", "Sherlock", "SCOUT"],
    "Standard": ["Atlas", "Sherlock", "Orbit", "SCOUT", "TESLA", "PIXEL", "BOLT"],
    "Comprehensive": [
        "Atlas",
        "Sherlock",
        "Orbit",
        "SCOUT",
        "TESLA",
        "Nexus",
        "PIXEL",
        "BOLT",
    ],
}
BROWSER = {"SCOUT", "TESLA", "Nexus", "PIXEL", "BOLT"}


class Audit(Strict):
    mode: Literal["Quick", "Standard", "Comprehensive"] = "Standard"
    modules: list[Module] | None = Field(default=None, min_length=1, max_length=8)
    project_id: int | None = Field(default=None, gt=0)
    directory: str = Field(default="", max_length=1024)
    log: str = Field(default="", max_length=524288)
    url: str = Field(default="", max_length=512)
    devices: list[Device] | None = Field(default=None, min_length=1, max_length=2)
    budget_s: int | None = Field(default=None, ge=5, le=300)
    samples: int = Field(default=1, ge=1, le=3)
    scenario: Scenario | None = None
    rule: Rule | None = None
    approved: bool = False
    repeat: bool = False

    @property
    def selected(self) -> list[Module]:
        return self.modules or DEFAULTS[self.mode]

    @property
    def profiles(self) -> list[Device]:
        if self.devices:
            return self.devices
        return ["desktop", "mobile"] if self.mode == "Comprehensive" else ["desktop"]

    @property
    def seconds(self) -> int:
        return (
            self.budget_s
            or {"Quick": 30, "Standard": 90, "Comprehensive": 180}[self.mode]
        )

    @property
    def loads(self) -> int:
        m = self.selected
        n = len(self.profiles)
        if not self.url:
            return 0
        return n * (
            int("SCOUT" in m or "TESLA" in m)
            + int("PIXEL" in m)
            + self.samples * int("BOLT" in m)
        ) + int(
            bool(
                self.scenario
                and ("SCOUT" in m or self.rule)
                and "desktop" in self.profiles
            )
        )

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        if self.project_id and self.directory:
            raise ValueError("Choose a registered project or a local folder")
        if len(set(self.selected)) != len(self.selected) or len(
            set(self.profiles)
        ) != len(self.profiles):
            raise ValueError("Choose unique modules and profiles")
        if self.url:
            Project(url=self.url)
            if RISK.search(urlsplit(self.url).path.replace("-", " ").replace("_", " ")):
                raise ValueError("Use a non-destructive entry point")
        if self.scenario:
            if not self.approved or self.scenario.url != self.url:
                raise ValueError("Review this exact workflow on the disposable target")
            if self.rule:
                if "Nexus" not in self.selected:
                    raise ValueError("Select Nexus for a saved expectation")
                Review(scenario=self.scenario, rule=self.rule, approved=True)
                if (
                    self.rule.split_double
                    and sum(
                        2 if s.action == "double" else 1 for s in self.scenario.steps
                    )
                    > 50
                ):
                    raise ValueError("Split workflow exceeds 50 steps")
            elif "SCOUT" not in self.selected:
                raise ValueError("Select SCOUT for an action-only workflow")
        elif self.approved or self.rule:
            raise ValueError("A reviewed scenario is required")
        if self.loads > 1 and not self.repeat:
            raise ValueError("Approve multiple loads separately")
        if self.scenario:
            steps = [s.model_dump_json() for s in self.scenario.steps]
            if not self.repeat and (
                len(set(steps)) != len(steps)
                or any(s.action == "double" for s in self.scenario.steps)
            ):
                raise ValueError("Approve repeated actions separately")
        return self

    def identity(self, folder: str) -> str:
        return digest(
            [
                self.project_id,
                folder,
                self.url,
                sorted(self.selected),
                sorted(self.profiles),
                self.samples,
                self.scenario.model_dump() if self.scenario else None,
                self.rule.model_dump() if self.rule else None,
            ]
        )
