"""Pure planning boundary. No browser or execution authority."""

import re
from typing import Literal, Protocol
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, ValidationError

from ..scout.models import Scenario, Step, Strict
from .discovery import Control, Interface

Profile = Literal[
    "normal", "impatient", "mobile", "poor network", "keyboard", "non-technical"
]


class Case(BaseModel):
    id: str = ""
    kind: str
    profile: Profile
    scenario: Scenario
    elements: list[str]
    purpose: str
    expected: str
    rationale: str
    preconditions: str = "Fresh isolated context. Use authorized synthetic fixtures."
    cleanup: str = "Discard the browser context after the run."
    confidence: Literal["high", "moderate", "low"]
    permissions: list[str]
    review: bool = False
    synthetic: str = ""
    repeatable: bool = True
    source: str = "inferred"
    heuristic: bool = False


class Planner(Protocol):
    def propose(self, view: Interface, profiles: list[Profile]) -> list[Case]: ...


class Approval(Strict):
    id: str
    expected: str = Field(default="", max_length=120)
    persist: bool = False
    disposable: bool = False
    repeat: bool = False


def compile_case(case: Case, a: Approval) -> Case:
    if a.id != case.id:
        raise ValueError("Unknown workflow")
    if case.review and not a.expected:
        raise ValueError("Define the exact expected visible text before running.")
    if a.repeat and (not case.repeatable or not a.disposable):
        raise ValueError("Only repeat resettable disposable workflows.")
    result = case.model_copy(deep=True)
    steps = result.scenario.steps
    if a.expected:
        if case.heuristic and steps[-1].action == "assert_page":
            steps.pop()
        expected = a.expected.replace("{data}", case.synthetic)
        steps.append(Step(action="assert_text", value=expected))
        result.source = "developer"
        result.expected = expected
        result.review = False
        result.heuristic = False
    if a.persist:
        if case.kind != "submit" or not a.expected or not case.synthetic:
            raise ValueError(
                "Persistence requires a save confirmation and a synthetic field."
            )
        value = case.synthetic
        steps.insert(0, Step(action="assert_absent", value=value))
        steps.extend(
            [
                Step(action="refresh"),
                Step(action="assert_text", value=value),
                Step(action="navigate", value=urlsplit(case.scenario.url).path),
                Step(action="assert_text", value=value),
            ]
        )
        result.expected += "; " + value + " survives refresh and revisit"
        result.kind = "persistence"
    result.scenario = Scenario.model_validate(result.scenario.model_dump())
    return result


def step(action: str, e: Control | None = None, value: str = "") -> Step:
    data = {"action": action, "value": value}
    if e:
        if e.role in {"button", "tab", "link"}:
            data.update(target=e.name, role=e.role)
        else:
            data.update(target=e.name, by="label")
    return Step.model_validate(data)


def sample(e: Control) -> str:
    if e.type == "number":
        return e.min or e.max or "2"
    if e.type == "email":
        return "river@example.test"
    if e.type == "url":
        return "https://example.test/"
    return "Test River".ljust(max(0, min(e.minlength, 120)), "x")[
        : e.maxlength if e.maxlength >= 0 else 120
    ]


class SemanticPlanner:
    def propose(self, view: Interface, profiles: list[Profile]) -> list[Case]:
        cases: list[Case] = []
        for e in view.controls:
            if e.reason:
                continue

            def add(
                kind: str,
                profile: Profile,
                actions: list[Step],
                expected: str,
                reason: str,
                *,
                control: Control = e,
                review: bool = False,
                heuristic: bool = False,
                fields: list[Control] | None = None,
                data: str = "",
                repeatable: bool = True,
            ) -> None:
                if profile not in profiles or (
                    control.mobile_only and profile != "mobile"
                ):
                    return
                mutating = any(
                    s.action
                    in {
                        "click",
                        "press",
                        "keyboard",
                        "tap",
                        "double",
                        "upload",
                        "fill",
                        "select",
                    }
                    for s in actions
                )
                title = (
                    f"{kind.replace('_', ' ').title()} · {control.name} · {profile}"[
                        :80
                    ]
                )
                cases.append(
                    Case(
                        kind=kind,
                        profile=profile,
                        scenario=Scenario(name=title, url=view.url, steps=actions),
                        elements=[x.id for x in (fields or [])] + [control.id],
                        purpose=title,
                        expected=expected,
                        rationale=reason,
                        confidence="low" if review or heuristic else "high",
                        permissions=["Open page"]
                        + (["Interact with disposable data"] if mutating else []),
                        cleanup="Close context. Reset disposable backend separately if it retains records."
                        if mutating
                        else "Discard context.",
                        review=review,
                        heuristic=heuristic,
                        synthetic=data,
                        repeatable=repeatable,
                    )
                )

            def page(value: str) -> Step:
                return step("assert_page", value=value)

            def state(value: str, e: Control = e) -> Step:
                return step("assert_state", e, value)

            try:
                if e.role == "link" and e.href:
                    path = urlsplit(e.href).path
                    assertions = [step("assert_url", value=path), page("nonempty")]
                    add(
                        "navigate",
                        "normal",
                        [step("click", e), *assertions],
                        "Reach " + path + " with content",
                        "Same-origin anchor href",
                    )
                    add(
                        "mobile_navigation",
                        "mobile",
                        [step("tap", e), *assertions, step("rotate"), page("nonempty")],
                        "Reach " + path + " after a tap and retain content on rotation",
                        "Anchor with a declared destination",
                    )
                    add(
                        "interrupted_navigation",
                        "impatient",
                        [step("click", e), step("interrupt"), *assertions],
                        "Destination survives early reload",
                        "Declared link destination",
                    )
                    add(
                        "slow_navigation",
                        "poor network",
                        [step("network", value="slow"), step("click", e), *assertions],
                        "Reach " + path + " with added latency",
                        "Declared link destination",
                    )
                    add(
                        "keyboard_navigation",
                        "keyboard",
                        [step("press", e, "Enter"), *assertions],
                        "Enter opens " + path,
                        "Native keyboard link behavior",
                    )
                elif e.type == "checkbox":
                    add(
                        "toggle",
                        "normal",
                        [
                            step("click", e),
                            state("unchecked" if e.checked else "checked"),
                        ],
                        "Checked state toggles",
                        "Native checkbox state observed",
                    )
                    add(
                        "toggle",
                        "keyboard",
                        [
                            step("press", e, "Space"),
                            state("unchecked" if e.checked else "checked"),
                        ],
                        "Space toggles checked state",
                        "Keyboard convention for checkboxes",
                    )
                elif e.type == "file":
                    add(
                        "upload",
                        "normal",
                        [step("upload", e), state("uploaded")],
                        "Synthetic file is attached",
                        "Native file input",
                        repeatable=False,
                    )
                elif len(e.options) > 1 and all(e.options[:2]):
                    options = e.options
                    add(
                        "filter_reset",
                        "normal",
                        [
                            s
                            for label in [options[1], options[0]]
                            for s in [
                                step("select", e, label),
                                state("option:" + label),
                            ]
                        ],
                        "Select the second option, then the first",
                        "Native select labels. Result contents require a contract.",
                    )
                elif e.role in {"textbox", "searchbox", "spinbutton"} and e.type in {
                    "text",
                    "email",
                    "url",
                    "number",
                    "search",
                    "textarea",
                }:
                    if e.required:
                        add(
                            "required",
                            "non-technical",
                            [step("fill", e), state("invalid")],
                            "Blank value is invalid",
                            "HTML required constraint",
                        )
                    if e.type in ("email", "url"):
                        add(
                            "invalid",
                            "non-technical",
                            [step("fill", e, "mistake"), state("invalid")],
                            "Malformed input is invalid",
                            "Native " + e.type + " constraint",
                        )
                    if e.minlength > 1 and e.minlength <= 120:
                        add(
                            "short_input",
                            "non-technical",
                            [
                                step("fill", e, "x" * (e.minlength - 1)),
                                state("invalid"),
                            ],
                            "Short input rejected",
                            "Declared minlength",
                        )
                    if 0 < e.maxlength < 120:
                        edge = "x" * e.maxlength
                        add(
                            "maxlength",
                            "normal",
                            [step("fill", e, edge + "x"), state("value:" + edge)],
                            "Extra character is excluded",
                            "Declared maxlength",
                        )
                    if e.type == "number":
                        for bound, offset in [(e.min, -1), (e.max, 1)]:
                            if bound:
                                add(
                                    "range_" + ("min" if offset < 0 else "max"),
                                    "normal",
                                    [
                                        step("fill", e, str(int(bound) + offset)),
                                        state("invalid"),
                                    ],
                                    "Out-of-range number rejected",
                                    "Declared numeric boundary",
                                )
                    if e.search or "search" in e.name.lower():
                        for kind, query in [
                            ("search", "sample"),
                            ("empty_search", "unmatched-4831"),
                        ]:
                            add(
                                kind,
                                "normal",
                                [step("fill", e, query), step("press", e, "Enter")],
                                "Define visible search outcome",
                                "No result dataset can be inferred",
                                review=True,
                                repeatable=False,
                            )
                elif e.role == "tab" and not e.selected:
                    add(
                        "tab",
                        "normal",
                        [step("click", e), state("selected")],
                        "Tab becomes selected",
                        "ARIA tab semantics",
                    )
                elif e.role == "button":
                    click = step("click", e)
                    if e.form >= 0 and e.type == "submit":
                        fields = [
                            f
                            for f in view.controls
                            if f.form == e.form and f.role != "button"
                        ]
                        if not fields or any(
                            f.reason
                            or f.type
                            not in {"text", "email", "number", "url", "textarea"}
                            or f.pattern
                            for f in fields
                        ):
                            continue
                        fills = [step("fill", f, sample(f)) for f in fields]
                        marker = sample(fields[0])
                        add(
                            "submit",
                            "normal",
                            [*fills, click],
                            "Define exact success text",
                            "Named form and submit control. Persistence is opt-in.",
                            review=True,
                            fields=fields,
                            data=marker,
                        )
                        add(
                            "repeat_submit",
                            "impatient",
                            [*fills, step("double", e)],
                            "Define the single-operation outcome",
                            "Check a disposable submit for duplicate effects",
                            review=True,
                            fields=fields,
                            data=marker,
                            repeatable=False,
                        )
                        if any(f.required for f in fields):
                            add(
                                "feedback",
                                "non-technical",
                                [
                                    step("fill", next(f for f in fields if f.required)),
                                    click,
                                    page("feedback"),
                                ],
                                "Visible recovery feedback",
                                "Live regions are only one feedback mechanism",
                                heuristic=True,
                                repeatable=False,
                            )
                        continue
                    if e.dialog:
                        dlg = Step(
                            action="assert_visible", role="dialog", target=e.dialog
                        )
                        add(
                            "dialog",
                            "keyboard",
                            [
                                click,
                                dlg,
                                step("keyboard", value="Escape"),
                                dlg.model_copy(
                                    update={"action": "assert_state", "value": "hidden"}
                                ),
                            ],
                            "Dialog opens and closes on Escape",
                            "Named dialog referenced by aria-controls",
                        )
                    if e.expanded:
                        add(
                            "expand",
                            "normal",
                            [click, state("expanded")],
                            "Control reports expanded",
                            "aria-expanded is false",
                        )
                        add(
                            "mobile_menu",
                            "mobile",
                            [
                                step("tap", e),
                                state("expanded"),
                                step("rotate"),
                                page("nonempty"),
                            ],
                            "Menu expands after touch",
                            "Disclosure control",
                        )
                    if re.search(r"retry|try again|reload", e.name, re.IGNORECASE):
                        add(
                            "recovery",
                            "poor network",
                            [
                                step("network", value="offline"),
                                click,
                                step("network", value="online"),
                                click,
                            ],
                            "Define the recovered state",
                            "Retry affordance and temporary offline policy",
                            review=True,
                        )
                    if not e.dialog and not e.expanded:
                        add(
                            "observe",
                            "normal",
                            [click, page("changed")],
                            "Look for visible feedback",
                            "No visible change is suspicious only. Supply expected text for a contract.",
                            heuristic=True,
                        )
                        add(
                            "repeat",
                            "impatient",
                            [step("double", e)],
                            "Define visible result after two clicks",
                            "Repeated activation may produce duplicate effects",
                            review=True,
                            repeatable=False,
                        )
                        add(
                            "activation",
                            "keyboard",
                            [step("press", e, "Enter"), page("changed")],
                            "Look for visible feedback after Enter",
                            "Keyboard activation heuristic",
                            heuristic=True,
                        )
            except ValidationError:
                continue

        def general(
            kind: str, profile: Profile, actions: list[Step], expected: str, reason: str
        ) -> None:
            if profile in profiles:
                title = f"{kind.replace('_', ' ').title()} · {profile} · {view.url}"[
                    :80
                ]
                cases.append(
                    Case(
                        kind=kind,
                        profile=profile,
                        scenario=Scenario(name=title, url=view.url, steps=actions),
                        elements=[],
                        purpose=title,
                        expected=expected,
                        rationale=reason,
                        confidence="low",
                        heuristic=True,
                        permissions=["Open page"],
                    )
                )

        focus = next(
            (e for e in view.controls if not e.reason and not e.mobile_only), None
        )
        if focus:
            general(
                "focus",
                "keyboard",
                [step("keyboard", value="Tab"), step("assert_page", value="focus")],
                "First tab stop has visible focus",
                "Outline or shadow heuristic",
            )
        if any(s["visible"] and s["kind"] == "progress" for s in view.signals):
            general(
                "loading",
                "normal",
                [step("assert_page", value="ready")],
                "Busy indicator disappears",
                "Visible progress signal",
            )
            general(
                "refresh_loading",
                "impatient",
                [step("interrupt"), step("assert_page", value="ready")],
                "Loading settles after reload",
                "Reload at document commit",
            )
        return cases
