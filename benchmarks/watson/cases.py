"""Controlled post-projection observations. Only rows enter the inference boundary."""

from aftercode.watson.models import Observation


def row(module, code, **details):
    return dict(module=module, code=code, **details)


def ci(code, **kw):
    return row("Orbit", code, stage="Build", **kw)


def browser(code, **kw):
    return row("SCOUT", code, **kw)


def rule(code, **kw):
    return row("Nexus", code, **kw)


def lab(code, value=None):
    return row("BOLT", code, value=value, metric="ms" if value else "")


def exit_signal():
    return ci("build.command", role="termination")


CASES = [
    [browser("network", path="p1", condition="HTTP 503"), rule("api_ui", path="p1")],
    [
        rule("persist", workflow="w"),
        rule("before_refresh", result="context", workflow="w"),
    ],
    [exit_signal(), ci("runtime.version", role="primary")],
    [
        ci("deps.conflict", role="primary"),
        row("Atlas", "Dependency lock", reliability="warning"),
    ],
    [rule("subtotal")],
    [rule("persist")],
    [lab("api", 1280), rule("eventually")],
    [row("PIXEL", "overlay", component="c"), browser("assert_visible", component="c")],
    [
        ci("runtime.version", role="primary"),
        row("PIXEL", "width", reliability="warning"),
    ],
    [exit_signal(), ci("typescript.compile", role="primary")],
    [rule("persist", component="c"), rule("persist", component="c", result="pass")],
    [exit_signal()],
    [browser("coverage", result="context")],
    [
        browser("assert_text", workflow="w"),
        browser("network", path="p2", workflow="w", condition="HTTP 500"),
    ],
    [rule("api_ui", path="p2"), browser("network", path="p3", condition="HTTP 404")],
    [ci("deps.missing", role="primary"), ci("runtime.version", role="secondary")],
    [rule("subtotal"), rule("sort")],
    [rule("sort")],
    [lab("task", 490), browser("assert_visible")],
    [lab("budget-load", 4100), lab("duplicate")],
    [browser("overflow", profile="mobile"), row("PIXEL", "width", profile="mobile")],
    [browser("exception", signature="x"), browser("exception", signature="x")],
    [ci("config.environment", role="primary"), exit_signal()],
    [rule("filter"), browser("assert_text")],
    [rule("api_ui", component="c"), rule("api_ui", component="c", result="pass")],
    [lab("api")],
    [row("Sherlock", "Possible unfinished work", reliability="warning")],
    [rule("persist", result="pass")],
    [lab("measurement", 80).copy() | {"result": "context"}],
    [rule("eventually", result="missing", reliability="incomplete")],
    [
        ci("module.missing", role="primary"),
        row("Sherlock", "Possible unfinished work", reliability="warning"),
    ],
    [lab("duplicate"), browser("assert_visible")],
]


def observations(index):
    return [
        Observation(
            id=str(i + 1),
            run="fixture",
            project=1,
            at=f"2026-01-01T00:00:0{i}Z",
            reference=f"/fixture/{i}",
            **({"condition": "controlled observation", "reliability": "confirmed"} | r),
        )
        for i, r in enumerate(CASES[index])
    ]
