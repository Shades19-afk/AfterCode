"""Only fixed DOM probes execute. Scenario fields are passed as data."""

from typing import Any, cast

from playwright.async_api import Locator, Page, expect

from .models import Config, Result, Step, origin

PROBES = {
    "exceptions": "No uncaught JavaScript exceptions",
    "requests": "No failed resources or HTTP errors",
    "images": "All loaded images decode",
    "overflow": "No visible horizontal overflow",
    "title": "Document has a title",
    "labels": "Visible form fields have labels",
    "names": "Visible controls have accessible names",
    "error screen": "No common application error screen",
}
DOM = """() => {
 const visible=e=>!!e.getClientRects().length && getComputedStyle(e).visibility!=='hidden';
 const named=e=>!!(e.getAttribute('aria-label')?.trim() ||
   e.getAttribute('aria-labelledby')?.split(/\\s+/).some(id=>document.getElementById(id)?.innerText.trim())
   || e.title?.trim() || Array.from(e.labels||[]).some(l=>l.innerText.trim()));
 const controls=s=>Array.from(document.querySelectorAll(s)).filter(visible);
 const images=Array.from(document.images);
 return {
  images:images.filter(i=>i.complete&&!i.naturalWidth).length,
  loading:images.filter(i=>!i.complete).length,
  overflow:Math.max(0,document.documentElement.scrollWidth-innerWidth),
  title:document.title.trim()?0:1,
  labels:controls('input:not([type=hidden],[type=button],[type=submit],[type=reset],[type=image]),textarea,select').filter(e=>!named(e)).length,
  names:controls('button,a[href],[role=button],[role=link],input[type=button],input[type=submit]').filter(e=>!(named(e)||e.innerText?.trim()||e.value?.trim()||e.querySelector('img[alt]')?.alt?.trim())).length,
  'error screen':/application error:|internal server error|something went wrong|unhandled runtime error|this page could not be found/i.test(document.body?.innerText.slice(0,3000)||'')?1:0
 }
}"""


def plan(c: Config) -> list[Result]:
    rows = []
    for size in ["desktop", "mobile"] if c.viewport == "both" else [c.viewport]:
        rows.append(
            Result(
                id=f"{size}-0",
                viewport=size,
                action="load",
                expected="Open " + c.url + " successfully",
            )
        )
        if c.scenario:
            for i, s in enumerate(c.scenario.steps, 1):
                loc = (
                    (s.role if s.by == "role" else s.by) + ": " + s.target
                    if s.target
                    else ""
                )
                rows.append(
                    Result(
                        id=f"{size}-{i}",
                        viewport=size,
                        action=s.action,
                        expected=(s.action.replace("_", " ") + " " + s.value).strip(),
                        locator=loc,
                    )
                )
        else:
            for i, (check, title) in enumerate(PROBES.items(), 1):
                rows.append(
                    Result(
                        id=f"{size}-{i}", viewport=size, action=check, expected=title
                    )
                )
    return rows


def baseline(r: Result, stats: dict[str, int]) -> None:
    count = stats[r.action]
    r.actual = f"{count} px" if r.action == "overflow" else f"{count} detected"
    if r.action == "images" and count and stats["blocked_images"]:
        r.status = "inconclusive"
        r.actual = "Image requests blocked by policy"
    elif count:
        r.status = (
            "failed" if r.action in {"exceptions", "requests", "images"} else "warning"
        )
    elif r.action == "images" and stats["loading"]:
        r.status = "inconclusive"
        r.actual = "Images still loading"
    elif r.action == "requests" and stats["pending"]:
        r.status = "inconclusive"
        r.actual = "Requests still in progress"
    elif r.action == "requests" and stats["blocked"]:
        r.status = "inconclusive"
        r.actual = "Requests blocked by origin or read-only policy"
    else:
        r.status = "passed"


def locator(page: Page, s: Step) -> Locator:
    if s.by == "role":
        return page.get_by_role(cast(Any, s.role), name=s.target, exact=True)
    if s.by == "text":
        return page.get_by_text(s.target, exact=True)
    if s.by == "testid":
        return page.get_by_test_id(s.target)
    return page.get_by_label(s.target, exact=True)


SNAPSHOT = """() => JSON.stringify([location.href,document.body?.innerText.slice(0,20000),
Array.from(document.querySelectorAll('[aria-expanded],[aria-selected],dialog,input[type=checkbox]')).slice(0,100)
.map(e=>[e.getAttribute('aria-expanded'),e.getAttribute('aria-selected'),e.open,e.checked])])"""
PAGE_TESTS = {
    "nonempty": "() => !!document.body?.innerText.trim() || !!document.querySelector('main img,main canvas, main video')",
    "ready": "() => !Array.from(document.querySelectorAll('[aria-busy=true],[role=progressbar],progress:not([value])')).some(e=>e.getClientRects().length)",
    "focus": "() => document.activeElement!==document.body && document.activeElement.matches(':focus-visible') && (getComputedStyle(document.activeElement).outlineStyle!=='none'||getComputedStyle(document.activeElement).boxShadow!=='none')",
    "feedback": "() => Array.from(document.querySelectorAll('[role=alert],[role=status],[aria-live]')).some(e=>e.getClientRects().length && e.innerText.trim())",
}


async def perform(page: Page, s: Step, c: Config, signals: dict[str, object]) -> None:
    el = locator(page, s)
    a = s.action
    v = s.value
    timeout = s.timeout_ms or c.timeout_ms
    page.set_default_timeout(timeout)
    if a in {"click", "double", "tap", "press", "keyboard"}:
        signals["before"] = await page.evaluate(SNAPSHOT)
    if a == "assert_page":
        if v == "changed":
            if "before" not in signals:
                raise ValueError("Missing initial observation")
            await page.wait_for_function(
                "before => (" + SNAPSHOT + ")() !== before",
                arg=signals["before"],
                timeout=timeout,
            )
        else:
            await page.wait_for_function(PAGE_TESTS[v], timeout=timeout)
        if v == "nonempty" and int(str(signals["document"])) >= 400:
            raise AssertionError
        return
    if a == "assert_absent":
        await expect(page.get_by_text(v, exact=True)).to_have_count(0, timeout=timeout)
        return
    if a == "network":
        signals.update(offline=v == "offline", latency=v == "slow")
        return
    if a == "rotate":
        size = page.viewport_size
        if size:
            await page.set_viewport_size(
                {"width": size["height"], "height": size["width"]}
            )
        return
    if a == "interrupt":
        await page.reload(wait_until="commit")
        return
    if a == "tap":
        await el.tap()
        return
    if a == "double":
        await el.dblclick()
        return
    if a == "keyboard":
        await page.keyboard.press(v)
        return
    if a in {"navigate", "refresh", "back"}:
        if a == "navigate":
            response = await page.goto(origin(c.url) + v)
        elif a == "refresh":
            response = await page.reload()
        else:
            before = page.url
            response = await page.go_back()
            if not response and before == page.url:
                raise AssertionError
        if response and response.status >= 400:
            raise AssertionError
    elif a == "click":
        await el.click()
    elif a == "fill":
        if await el.get_attribute("type") == "password":
            raise ValueError("Password input blocked")
        await el.fill(v)
    elif a == "select":
        await el.select_option(label=v)
    elif a == "upload":
        await el.set_input_files(
            {
                "name": "sample.txt",
                "mimeType": "text/plain",
                "buffer": b"AfterCode synthetic fixture",
            }
        )
    elif a == "scroll":
        await page.mouse.wheel(0, int(v))
    elif a == "hover":
        await el.hover()
    elif a == "press":
        await el.press(v)
    elif a == "wait":
        await el.wait_for(state="visible")
    elif a == "assert_text":
        if s.target:
            await expect(el).to_be_visible(timeout=timeout)
            await expect(el).to_contain_text(v, timeout=timeout, use_inner_text=True)
        else:
            await expect(page.get_by_text(v, exact=True).first).to_be_visible(
                timeout=timeout
            )
    elif a == "assert_visible":
        await expect(el).to_be_visible(timeout=timeout)
    elif a == "assert_url":
        await expect(page).to_have_url(origin(c.url) + v, timeout=timeout)
    elif a == "assert_state":
        if v in {"valid", "invalid"}:
            if await el.evaluate("e=>e.willValidate && e.validity.valid===true") != (
                v == "valid"
            ) or not await el.evaluate("e=>e.willValidate"):
                raise AssertionError
        elif v == "uploaded":
            if await el.evaluate("e=>e.files?.[0]?.name") != "sample.txt":
                raise AssertionError
        elif v.startswith("option:"):
            await expect(el.locator("option:checked")).to_have_text(
                v[7:], timeout=timeout
            )
        elif v in {"expanded", "selected"}:
            await expect(el).to_have_attribute("aria-" + v, "true", timeout=timeout)
        elif v == "focused":
            await expect(el).to_be_focused(timeout=timeout)
        elif v.startswith("value:"):
            await expect(el).to_have_value(v[6:], timeout=timeout)
        elif v in {"checked", "unchecked"}:
            await expect(el).to_be_checked(checked=v == "checked", timeout=timeout)
        elif v == "empty":
            await expect(el).to_be_empty(timeout=timeout)
        elif v == "hidden":
            await expect(el).to_be_hidden(timeout=timeout)
        else:
            await expect(el).to_be_enabled(enabled=v == "enabled", timeout=timeout)
