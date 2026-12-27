from typing import Self

from pydantic import Field, model_validator

from ..scout.models import Scenario, Strict, Target


class Device(Strict):
    width: int = Field(ge=280, le=2048)
    height: int = Field(ge=300, le=1440)

    @property
    def key(self) -> str:
        return f"{self.width}x{self.height}"


class Region(Strict):
    x: int = Field(ge=0, lt=2048)
    y: int = Field(ge=0, lt=1440)
    width: int = Field(gt=0, le=2048)
    height: int = Field(gt=0, le=1440)


class Audit(Target):
    devices: list[Device] = Field(min_length=1, max_length=6)
    tolerance: int = Field(default=12, ge=0, le=254)
    threshold: float = Field(default=0.1, ge=0, lt=100)
    ignore: list[Region] = Field(default_factory=list, max_length=12)
    ignore_approved: bool = False
    fit: bool = False
    target: str = Field(default="", pattern=r"^[\w.:-]*$", max_length=100)
    expected: str = Field(default="", max_length=120)
    scenario: Scenario | None = None
    approved: bool = False
    repeat: bool = False

    @model_validator(mode="after")
    def review(self) -> Self:
        if len({d.key for d in self.devices}) != len(self.devices):
            raise ValueError("Choose distinct viewport sizes")
        if self.ignore and not self.ignore_approved:
            raise ValueError("Approve the ignored rectangles for this run")
        if bool(self.target) != bool(self.expected):
            raise ValueError("Provide both the element ID and expected text")
        if self.scenario:
            if self.scenario.url != self.url or not self.approved:
                raise ValueError("Review and approve the workflow for this target")
            actions = [s.action for s in self.scenario.steps]
            if "rotate" in actions:
                raise ValueError("Use the matrix for orientation changes")
            if "double" in actions and not self.repeat:
                raise ValueError("Double clicks require repeat approval")
            if self.repeat and "double" not in actions and len(actions) > 25:
                raise ValueError("Replayed workflows must have at most 25 steps")
        elif self.repeat or self.approved:
            raise ValueError("Select a disposable scenario first")
        return self

    def workflow(self) -> Scenario | None:
        scenario = self.scenario
        if (
            scenario
            and self.repeat
            and all(s.action != "double" for s in scenario.steps)
        ):
            return scenario.model_copy(update={"steps": scenario.steps * 2})
        return scenario
