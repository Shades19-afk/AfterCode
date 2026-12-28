"""Curated, inert guidance. Only observed locations may be displayed."""

from typing import NamedTuple

from .models import Cause


class Guide(NamedTuple):
    component: str
    explanation: str
    beginner: str
    inspect: str
    remediation: str
    check: str
    alternative: str
    risk: str


GUIDES: dict[Cause, Guide] = {
    "request": Guide(
        "Request handler",
        "A failed request may interrupt data delivery.",
        "A request failed. Check what the page needed from it.",
        "Compare the failing route, status and response with its consumer.",
        "Correct the route or service response and handle failure explicitly.",
        "Compare the same request with a known good response and check the dependent view.",
        "A nonessential resource could have failed independently.",
        "Retries can duplicate writes.",
    ),
    "runtime": Guide(
        "CI runtime",
        "The selected runtime may violate an engine constraint.",
        "The build may use an incompatible tool version.",
        "Compare the runner version with the declared supported range.",
        "Align the runner and development runtime with the supported range.",
        "On an isolated runner vary only the runtime and compare install outcomes.",
        "A transitive package may declare a narrower range.",
        "Runtime changes may break native dependencies.",
    ),
    "dependencies": Guide(
        "Dependency resolution",
        "Package constraints or the lockfile may prevent a consistent install.",
        "The project may ask for packages that cannot work together.",
        "Check manager selection, peer ranges and lockfile consistency.",
        "Align conflicting ranges and review lockfile changes.",
        "Compare clean installation results with only the disputed version changed.",
        "A different package manager or unavailable registry may explain the failure.",
        "A lockfile refresh may also change indirect dependencies.",
    ),
    "configuration": Guide(
        "Build configuration",
        "The manifest, script or environment may omit a required setting.",
        "The build may be missing a setting or a task.",
        "Compare required configuration names and scripts with the selected job.",
        "Restore the missing declaration in the correct environment.",
        "Check presence without printing values, then compare a disposable build.",
        "The wrong working directory may have been selected.",
        "A shared setting can affect other environments.",
    ),
    "calculation": Guide(
        "Subtotal calculation",
        "Operand selection, units or rounding may violate the reviewed subtotal rule.",
        "The total did not match the agreed calculation.",
        "Compare the displayed quantity and unit price with the inputs used for the total.",
        "Use consistent units and one documented rounding policy.",
        "Calculate the same example independently and include fractional and zero values.",
        "The rule may exclude an intended discount.",
        "Rounding changes may affect existing invoices.",
    ),
    "persistence": Guide(
        "Write and reload path",
        "The write may not survive a fresh read of the same record.",
        "The saved item did not match after a reload.",
        "Compare the record identifier, committed state and reload response.",
        "Align the write key with the read key and invalidate stale data on commit.",
        "With disposable data compare a direct read after commit with a fresh page load.",
        "The view may read from a stale cache.",
        "Extra reads can increase latency.",
    ),
    "acknowledgement": Guide(
        "Save acknowledgement",
        "The pre-refresh text could indicate success before durable confirmation.",
        "The message appeared, but the expected saved state did not survive refresh.",
        "Check whether the earlier text really promises a completed save.",
        "If it does, show success only after durable confirmation and surface rejected writes.",
        "Compare message timing with the write result, then simulate a rejected save on a fixture.",
        "The text may describe a different action.",
        "Waiting for confirmation may delay feedback.",
    ),
    "binding": Guide(
        "View state",
        "The rendered state may use a stale or mismatched data projection.",
        "The page did not show the expected result.",
        "Compare record keys and the returned field with the value the view reads.",
        "Align state updates and field mapping with the reviewed contract.",
        "Compare a known response with the rendered state after one update.",
        "The expectation may reference an obsolete field.",
        "Refreshing state can overwrite unsaved edits.",
    ),
    "latency": Guide(
        "Performance critical path",
        "Request or rendering cost may consume the available time budget.",
        "The recorded operation took longer than expected.",
        "Compare request timing and main-thread work with the relevant deadline.",
        "Reduce the measured bottleneck before changing the timeout.",
        "Compare repeated approved samples on the same profile and trace the slow interval.",
        "Temporary machine load can inflate laboratory timings.",
        "Deferring work may delay interactions.",
    ),
    "layout": Guide(
        "Viewport layout",
        "An element may extend past its container or obstruct another control.",
        "Part of the page may be hard to see or reach.",
        "Inspect the marked bounds, stacking order and viewport constraints.",
        "Adjust sizing or stacking so the intended target remains accessible.",
        "At the recorded width compare the capture and test keyboard focus on an approved fixture.",
        "Intentional overlays can trigger geometry warnings.",
        "Changing stacking order can hide other controls.",
    ),
    "exception": Guide(
        "Browser execution",
        "An uncaught exception may interrupt the current handler.",
        "A page script reported an error.",
        "Match the exception time with the active step and inspect its stack locally.",
        "Handle the failing input at the earliest confirmed boundary.",
        "Compare the handler with valid and missing data and confirm the exception disappears.",
        "A background script may be unrelated.",
        "Suppressing errors can conceal data loss.",
    ),
    "compilation": Guide(
        "Compiler or module resolver",
        "The build may reject an import or type contract.",
        "The build could not use part of the project as written.",
        "Compare the first compiler diagnostic with the referenced declaration.",
        "Correct the incompatible type or import at the reported boundary.",
        "Compare a clean type check and build with the same dependency versions.",
        "Generated declarations may be out of date.",
        "A public type change may break consumers.",
    ),
    "ordering": Guide(
        "List ordering",
        "The sort key or comparator may disagree with the reviewed ordering.",
        "The list is in an unexpected order.",
        "Check direction, numeric coercion and locale.",
        "Apply the documented comparison to the correct column.",
        "Compare a small list containing ties and multi-digit values with an independent ordering.",
        "The contract may assume another locale.",
        "Sorting can change pagination.",
    ),
    "duplicate": Guide(
        "Request lifecycle",
        "Repeated uncached requests may duplicate work.",
        "The same resource was requested more than once.",
        "Inspect request initiators and cache headers.",
        "Coalesce equivalent reads where freshness permits.",
        "Compare network counts on a fresh load and a deliberate refresh.",
        "Separate consumers may require independent reads.",
        "Shared responses may become stale.",
    ),
}
