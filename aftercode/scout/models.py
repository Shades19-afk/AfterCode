import os
import re
from datetime import UTC, datetime
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def now() -> str:
    return datetime.now(UTC).isoformat()


def origin(url: str) -> str:
    p = urlsplit(url)
    if (
        p.scheme not in ("http", "https")
        or not p.hostname
        or p.username is not None
        or not re.fullmatch(r"[A-Za-z0-9.-]+|::1", p.hostname)
        or re.search(r"[\\\s]", url)
    ):
        raise ValueError("Use a plain HTTP or HTTPS URL without credentials.")
    default = 443 if p.scheme == "https" else 80
    host = "[::1]" if p.hostname == "::1" else p.hostname
    return f"{p.scheme}://{host}" + (
        f":{p.port}" if p.port is not None and p.port != default else ""
    )


def check_target(url: str) -> str:
    selected = origin(url)
    if re.search(r"[?#%\x00-\x20]", url):
        raise ValueError("Use a plain URL without query or fragment.")
    allowed = os.getenv("AFTERCODE_STAGING_ORIGINS", "").split(",")
    if urlsplit(url).hostname not in (
        "localhost",
        "127.0.0.1",
        "::1",
    ) and selected not in [s.strip().rstrip("/") for s in allowed]:
        raise ValueError("Use loopback or explicitly authorize the staging origin.")
    return url


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


Action = Literal[
    "tap",
    "rotate",
    "keyboard",
    "network",
    "double",
    "interrupt",
    "assert_page",
    "assert_absent",
    "navigate",
    "click",
    "fill",
    "select",
    "upload",
    "scroll",
    "hover",
    "press",
    "refresh",
    "back",
    "wait",
    "assert_text",
    "assert_visible",
    "assert_url",
    "assert_state",
    "screenshot",
]
ROLES = {
    "dialog",
    "progressbar",
    "alert",
    "button",
    "link",
    "textbox",
    "checkbox",
    "radio",
    "combobox",
    "option",
    "switch",
    "heading",
    "tab",
    "status",
    "menuitem",
    "spinbutton",
    "searchbox",
    "slider",
    "listitem",
}
TARGETED = {
    "tap",
    "double",
    "click",
    "fill",
    "select",
    "upload",
    "hover",
    "press",
    "wait",
    "assert_visible",
    "assert_state",
}
STATES = {
    "checked",
    "unchecked",
    "enabled",
    "disabled",
    "hidden",
    "empty",
    "valid",
    "invalid",
    "uploaded",
    "expanded",
    "selected",
    "focused",
}


class Step(Strict):
    action: Action
    by: Literal["role", "label", "text", "testid"] = "role"
    role: str = "button"
    target: str = Field(default="", max_length=120)
    value: str = Field(default="", max_length=240)
    timeout_ms: int | None = Field(default=None, ge=200, le=30000)

    @model_validator(mode="after")
    def validate_step(self) -> Self:
        a = self.action
        for key, values in {
            "network": {"offline", "slow", "online"},
            "keyboard": {"Tab", "Enter", "Space", "Escape"},
            "assert_page": {"changed", "nonempty", "ready", "focus", "feedback"},
        }.items():
            if a == key and self.value not in values:
                raise ValueError("Unsupported browser operation")
        if a == "assert_absent" and not self.value:
            raise ValueError("Expected absent text is required")
        if self.role not in ROLES or (a in TARGETED and not self.target):
            raise ValueError("Choose an accessible role and a nonempty target.")
        if (
            a
            in {
                "navigate",
                "assert_url",
                "assert_text",
                "select",
                "press",
                "assert_state",
                "scroll",
            }
            and not self.value
        ):
            raise ValueError("An expected value is required.")
        if a in {"navigate", "assert_url"} and not re.fullmatch(
            r"/(?!/)[\w./-]*", self.value
        ):
            raise ValueError("Use a same-origin path starting with /.")
        if a == "scroll" and not re.fullmatch(r"-?\d{1,4}", self.value):
            raise ValueError("Scroll by up to 9999 pixels.")
        if a == "press" and self.value not in {
            "Enter",
            "Escape",
            "Space",
            "Tab",
            "ArrowUp",
            "ArrowDown",
            "ArrowLeft",
            "ArrowRight",
            "Home",
            "End",
        }:
            raise ValueError("Unsupported key.")
        if (
            a == "assert_state"
            and self.value not in STATES
            and not self.value.startswith(("value:", "option:"))
        ):
            raise ValueError(
                "Expected checked, unchecked, enabled, disabled, hidden, empty or value:…"
            )
        if (
            a
            not in {
                "keyboard",
                "network",
                "assert_page",
                "assert_absent",
                "navigate",
                "assert_url",
                "assert_text",
                "select",
                "press",
                "assert_state",
                "scroll",
                "fill",
            }
            and self.value
        ):
            raise ValueError("This action does not accept a value.")
        if re.search(
            r"(?i)\b(password|secret|token|api.key|credit card|authorization|bearer)\b|ghp_|sk-live",
            self.target + " " + self.value,
        ):
            raise ValueError("Only use synthetic non-secret test fields.")
        if a in {"click", "press", "tap", "double"} and re.search(
            r"\b(delete|destroy|pay|purchase|checkout|transfer|buy|place order|subscribe)\b",
            self.target,
            re.IGNORECASE,
        ):
            raise ValueError("Destructive and payment controls are unsupported.")
        return self


class Target(Strict):
    url: str = Field(max_length=512)
    validate_url = field_validator("url")(check_target)


class Scenario(Target):
    name: str = Field(min_length=1, max_length=80)
    steps: list[Step] = Field(min_length=1, max_length=50)


class Definition(Strict):
    scenario: Scenario
    project_id: int | None = Field(default=None, gt=0)


SIZES = {"desktop": (1366, 768), "tablet": (820, 1180), "mobile": (390, 844)}


class Config(Target):
    scenario: Scenario | None = None
    project_id: int | None = Field(default=None, gt=0)
    viewport: Literal["both", "desktop", "tablet", "mobile"] = "both"
    browser: Literal["chromium", "firefox", "webkit"] = "chromium"
    headed: bool = False
    trace: bool = False
    video: bool = False
    timeout_ms: int = Field(default=5000, ge=200, le=30000)
    budget_s: int = Field(default=90, ge=3, le=300)
    max_screenshots: int = Field(default=12, ge=2, le=30)

    @model_validator(mode="after")
    def same_target(self) -> Self:
        if self.scenario and self.scenario.url != self.url:
            raise ValueError("Scenario and run targets must match.")
        return self


class Result(BaseModel):
    id: str
    viewport: str
    action: str
    expected: str
    locator: str = ""
    status: Literal[
        "pending",
        "running",
        "passed",
        "failed",
        "warning",
        "inconclusive",
        "skipped",
        "error",
    ] = "pending"
    actual: str = ""
    at: str = ""
    url: str = ""
    screenshot: str = ""
    duration_ms: int = 0


class Event(BaseModel):
    at: str = Field(default_factory=now)
    step: str
    kind: str
    message: str


class Report(BaseModel):
    id: str
    config: Config
    started_at: str = Field(default_factory=now)
    duration_ms: int = 0
    status: Literal[
        "queued",
        "running",
        "paused",
        "passed",
        "failed",
        "cancelled",
        "error",
        "inconclusive",
    ] = "queued"
    steps: list[Result] = Field(default_factory=list)
    events: list[Event] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)
    frame: int = 0
    message: str = ""
