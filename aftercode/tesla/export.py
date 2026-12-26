"""Render only validated, resolved planner operations."""

import json
from urllib.parse import urlsplit

from ..scout.checks import PAGE_TESTS, SNAPSHOT
from ..scout.models import Step, origin
from .planner import Case


def q(text: str) -> str:
    return json.dumps(text, ensure_ascii=True)


def markdown(c: Case) -> str:
    rows = [
        "# TESLA test plan",
        c.kind + " · " + c.profile,
        "    " + c.purpose,
        "## Preconditions",
        c.preconditions,
        "    " + c.scenario.url,
        "## Permissions",
        *c.permissions,
        "## Steps",
    ]
    for i, s in enumerate(c.scenario.steps, 1):
        rows.append(f"    {i}. {s.action} {s.by} {s.role} {s.target} {s.value}")
    rows.extend(
        [
            "## Expected outcome",
            f"{c.source} · {c.confidence} confidence",
            "    " + c.expected,
            c.rationale,
            "## Cleanup",
            c.cleanup,
        ]
    )
    return "\n\n".join(rows)


def action(s: Step) -> str:
    target = q(s.target)
    loc = (
        f"page.getByRole({q(s.role)}, {{name: {target}, exact: true}})"
        if s.by == "role"
        else f"page.getByLabel({target}, {{exact:true}})"
    )
    v = q(s.value)
    a = s.action
    if a in ("click", "tap", "double"):
        return f"await {loc}.{'dblclick' if a == 'double' else a}();"
    if a == "press":
        return f"await {loc}.press({v});"
    if a == "keyboard":
        return f"await page.keyboard.press({v});"
    if a == "assert_url":
        return f"await expect(page).toHaveURL(new URL({v}, base).href);"
    if a == "assert_text":
        return (
            f"await expect(page.getByText({v}, {{exact:true}}).first()).toBeVisible();"
        )
    if a == "assert_absent":
        return f"await expect(page.getByText({v}, {{exact:true}})).toHaveCount(0);"
    if a == "assert_visible":
        return f"await expect({loc}).toBeVisible();"
    if a == "fill":
        return f"await {loc}.fill({v});"
    if a == "select":
        return f"await {loc}.selectOption({{label:{v}}});"
    if a == "upload":
        return f"await {loc}.setInputFiles({{name:'sample.txt', mimeType:'text/plain', buffer:Buffer.from('AfterCode synthetic fixture')}});"
    if a == "assert_state":
        if s.value in ("invalid", "valid"):
            return f"await expect({loc}).toHaveJSProperty('willValidate', true);\n  await expect({loc}.evaluate(e => (e as HTMLInputElement).validity.valid)).resolves.toBe({str(s.value == 'valid').lower()});"
        if s.value.startswith("option:"):
            return f"await expect({loc}.locator('option:checked')).toHaveText({q(s.value[7:])});"
        if s.value.startswith("value:"):
            return f"await expect({loc}).toHaveValue({q(s.value[6:])});"
        if s.value in ("expanded", "selected"):
            return f"await expect({loc}).toHaveAttribute('aria-{s.value}', 'true');"
        if s.value == "uploaded":
            return f"expect(await {loc}.evaluate(e => (e as HTMLInputElement).files?.[0]?.name)).toBe('sample.txt');"
        return (
            f"await expect({loc})."
            + {
                "checked": "toBeChecked();",
                "unchecked": "not.toBeChecked();",
                "hidden": "toBeHidden();",
            }[s.value]
        )
    if a == "rotate":
        return "await page.setViewportSize({width:844,height:390});"
    if a == "network":
        return f"network = {v};"
    if a == "refresh":
        return "await page.reload();"
    if a == "interrupt":
        return "await page.reload({waitUntil:'commit'});"
    if a == "navigate":
        return f"await page.goto(new URL({v},base).href);"
    if a == "assert_page":
        if s.value == "changed":
            return "await expect.poll(() => page.evaluate(snapshot)).not.toBe(before);"
        return (
            f"await page.waitForFunction({q('(' + PAGE_TESTS[s.value] + ')()')});"
            + (
                "\n  expect(documentStatus).toBeLessThan(400);"
                if s.value == "nonempty"
                else ""
            )
        )
    raise ValueError("Unsupported export action")


def typescript(case: Case) -> str:
    if case.review:
        raise ValueError("Define the expected outcome first")
    mobile = case.profile == "mobile"
    source = case.scenario
    lines = [
        "import { test, expect } from '@playwright/test';",
        "import { setTimeout as latency } from 'node:timers/promises';",
        "",
        "// Review before execution. Use disposable application data only.",
        "test.use({serviceWorkers:'block', viewport:"
        + (
            "{width:390,height:844}, hasTouch:true"
            if mobile
            else "{width:1366,height:768}"
        )
        + "});",
        "test(" + q(source.name) + ", async ({page, context}) => {",
        "  if (process.env.AFTERCODE_DISPOSABLE !== '1') throw Error('Confirm disposable target');",
        "  const base = new URL(process.env.AFTERCODE_BASE_URL || "
        + q(origin(source.url))
        + ");",
        """  if (!['http:', 'https:'].includes(base.protocol) || base.username || base.password ||
      (!['localhost','127.0.0.1','[::1]'].includes(base.hostname) &&
        !process.env.AFTERCODE_STAGING_ORIGINS?.split(',').includes(base.origin))) throw Error('Unauthorized origin');
  let network = 'online';
  let documentStatus = 0;
  page.on('response', r => { if (r.request().isNavigationRequest()) documentStatus = r.status(); });
  await context.routeWebSocket('**/*', socket => socket.close());
  await context.route('**/*', async route => {
    const req = route.request();
    if (new URL(req.url()).origin !== base.origin || network === 'offline' ||
        (req.isNavigationRequest() && req.frame() !== page.mainFrame())) return route.abort();
    if (network === 'slow') await latency(350);
    const response = await route.fetch({maxRedirects:0});
    const next = response.headers()['location'];
    if (next && new URL(next,req.url()).origin !== base.origin) return route.abort();
    await route.fulfill({response});
  });""",
        "  const initial = await page.goto(new URL("
        + q(urlsplit(source.url).path)
        + ",base).href);",
        "  expect(initial?.ok()).toBeTruthy();",
    ]
    for i, s in enumerate(source.steps):
        if (
            i + 1 < len(source.steps)
            and source.steps[i + 1].action == "assert_page"
            and source.steps[i + 1].value == "changed"
        ):
            lines.extend(
                [
                    "  const snapshot = " + q("(" + SNAPSHOT + ")()") + ";",
                    "  const before = await page.evaluate(snapshot);",
                ]
            )
        lines.append("  " + action(s))
    return "\n".join([*lines, "});", ""])
