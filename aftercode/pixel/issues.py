"""Fixed guidance. Browser measurements supply only observations and coordinates."""

from ..ingest import clean
from .models import Audit, Device

# Expected behavior, likely cause, correction
LAYOUT = {
    "width": (
        "Page fits horizontally",
        "A child may have a rigid minimum width",
        "Inspect the widest child and use min-width:0 or max-width:100%.",
    ),
    "edge": (
        "Control fits the viewport",
        "A fixed width or offset extends outside the screen",
        "Wrap the control group and constrain inline size.",
    ),
    "clip": (
        "Control remains visible",
        "An ancestor clips the control",
        "Move the control inside the padding edge or remove the clipping rule.",
    ),
    "truncate": (
        "Text fits its box",
        "Wrapping or block height may be restricted",
        "Allow wrapping and auto height or expose the full text on focus.",
    ),
    "container": (
        "Content fits its container",
        "A constrained parent hides interactive content",
        "Use flexible tracks or an accessible scroll region.",
    ),
    "touch": (
        "Touch area reaches 24 CSS px per side or has sufficient spacing",
        "The control has a small hit area",
        "Increase padding or verify the spacing exception.",
    ),
    "nav": (
        "Expanded mobile control reveals a panel",
        "aria-expanded and the associated panel disagree",
        "Synchronise aria-controls, hidden and aria-expanded.",
    ),
}
INTERACTION = {
    "panel": (
        "Open menu or dialog fits",
        "Positioning ignores an edge or clipping ancestor",
        "Flip placement near edges and bound size with viewport units.",
    ),
    "fixed": (
        "Pinned content leaves controls usable",
        "Fixed or sticky content intercepts the centre",
        "Reserve inset space or set scroll-padding.",
    ),
    "overlap": (
        "Interactive targets have distinct hit areas",
        "The controls share screen space",
        "Use grid or flex gap and check absolute offsets.",
    ),
    "overlay": (
        "Pointer reaches the control",
        "A layer intercepts centre hits",
        "Check stacking order and use pointer-events:none for decoration only.",
    ),
    "shift": (
        "Layout stays stable without input",
        "Late content may displace existing elements",
        "Reserve intrinsic dimensions and preload critical fonts.",
    ),
    "text": (
        "Approved final text appears",
        "The resulting state differs from the reviewed workflow",
        "Check state updates and repeated action handling.",
    ),
    "diff": (
        "Render stays within the approved change budget",
        "Pixels differ from the approved reference",
        "Review changed regions and styles before approving an intentional update.",
    ),
}
ACCESS = {
    "tab": (
        "Standalone control reachable by Tab",
        "A custom widget lacks a tab stop",
        "Use a native control or implement keyboard semantics.",
    ),
    "focus": (
        "Keyboard focus has a visible indicator",
        "No outline or shadow was measured",
        "Verify custom indicators or add a contrasting :focus-visible outline.",
    ),
    "motion": (
        "Reduced motion avoids repeated movement",
        "A transform keeps running under reduce",
        "Disable nonessential movement in prefers-reduced-motion: reduce.",
    ),
}
AXE = {
    "button-name": (
        "Button has an accessible name",
        "Button text or labelling is missing",
        "Add visible text or aria-label.",
    ),
    "link-name": (
        "Link has an accessible name",
        "No discernible link text",
        "Add descriptive link text.",
    ),
    "label": (
        "Field has an accessible name",
        "The field lacks an associated label",
        "Connect a visible label using for and id.",
    ),
    "select-name": (
        "Selector has an accessible name",
        "The select has no effective label",
        "Associate a label with the select.",
    ),
    "image-alt": (
        "Image has a text alternative",
        "Alternative text is missing",
        "Supply meaningful alt text or empty alt for decoration.",
    ),
    "color-contrast": (
        "Text meets contrast requirements",
        "Foreground and background are too similar",
        "Increase contrast to 4.5:1 for normal text or 3:1 for large text.",
    ),
    "heading-order": (
        "Heading levels follow a logical sequence",
        "A heading level was skipped",
        "Review the document outline and style headings independently.",
    ),
    "html-has-lang": (
        "Page language declared",
        "The root language is missing",
        "Set lang on the html element.",
    ),
    "document-title": (
        "Document has a title",
        "The head lacks a usable title",
        "Add a descriptive title element.",
    ),
    "aria-required-attr": (
        "ARIA roles include required attributes",
        "Widget state is unspecified",
        "Set and update required ARIA properties for the role.",
    ),
    "aria-valid-attr-value": (
        "ARIA values are valid",
        "An attribute uses an unsupported value",
        "Check the value and any referenced IDs.",
    ),
}


def finding(raw: dict, spec: Audit, device: Device, index: int, image: str) -> dict:
    code = raw["code"]
    expected, why, fix = {**LAYOUT, **INTERACTION, **ACCESS, **AXE}[code]
    category = (
        "Accessibility"
        if code in ACCESS or code in AXE
        else "Responsive"
        if code in LAYOUT
        else "Visual"
        if code == "diff"
        else "Interaction"
    )
    confirmed = (
        (code in AXE and code != "heading-order")
        or code in ("text", "diff")
        or (code == "width" and spec.fit)
    )
    high = confirmed or code in (
        "fixed",
        "overlay",
        "overlap",
        "panel",
        "nav",
        "clip",
        "edge",
    )
    locator = clean(raw["locator"])[:600]
    return {
        "id": index,
        "code": code,
        "category": category,
        "viewport": device.key,
        "classification": "Confirmed" if confirmed else "Warning",
        "severity": "High" if high else "Medium",
        "confidence": "High" if confirmed else "Moderate",
        "locator": locator,
        "box": raw["box"],
        "expected": expected,
        "observed": clean(raw["observed"])[:500],
        "explanation": why,
        "correction": fix,
        "reproduce": f"Open at {device.key}. "
        + ("Replay the approved workflow. " if spec.scenario else "")
        + ("Press Tab to the recorded stop. " if code == "focus" else "")
        + ("Enable reduced motion. " if code == "motion" else "")
        + f"Inspect {locator} against the recorded measurement.",
        "screenshot": f"{image}/{raw.get('frame', 'current')}?issue={index}",
    }
