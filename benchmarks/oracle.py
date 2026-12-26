"""Separate positive and negative controls for the paired application labels."""

import json

from playwright.sync_api import sync_playwright

from .common import OUT, ROOT, target, write
from .server import APPS


def observe(p, app, i):
    def click(selector):
        p.locator(selector).click()

    def text(selector):
        return p.locator(selector).inner_text()

    if app == "store":
        if i == 1:
            click("#add")
            return text("#total") == "Subtotal $24.00"
        if i == 2:
            click("[type=checkbox]")
            return "Saucer" not in text(".shelf")
        if i == 3:
            click("#sort")
            return p.locator("article h2").all_inner_texts() == [
                "Saucer",
                "Tea bowl",
                "Stoneware mug",
            ]
        if i == 4:
            click("a")
            return "Second collection" in text("body")
        if i == 5:
            click("#coupon")
            return text("#promo") == "10% applied"
        if i == 6:
            p.fill("input[type=search]", "zzz")
            return text("#summary") == "No pieces found"
        if i == 7:
            p.dblclick("#pin")
            return text("#pinned") == "1 saved piece"
        if i == 8:
            p.wait_for_timeout(2800)
            return not p.locator("progress").count()
        if i == 9:
            return p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        return p.evaluate(
            "()=>{const el=document.querySelector('#qty');el.value='0';return !el.checkValidity()}"
        )
    if app == "tasks":
        if i == 1:
            p.fill("#subject", "Fresh title")
            click("#write button")
            p.reload()
            return "Fresh title" in text("ol")
        if i == 2:
            click("#weekly")
            click("#weekly")
            return text("ol").count("Review week") == 1
        if i == 3:
            click("li:first-child input")
            return p.is_checked("li:first-child input")
        if i == 4:
            p.fill("#revision", "Renamed")
            click("#edit button")
            return text("li:first-child span") == "Renamed"
        if i == 5:
            click("#archive")
            return "Call studio" not in text("ol")
        if i == 6:
            p.select_option("#group", index=1)
            return "Pack lunch" not in text("ol")
        if i == 7:
            with p.expect_response("**/ping"):
                click("#retry")
            p.wait_for_function(
                "document.querySelector('#sync').innerText!=='Offline copy'"
            )
            return text("#sync") == "Up to date"
        if i == 8:
            click("[aria-controls]")
            return p.is_visible("#trends")
        if i == 9:
            return p.evaluate("!document.querySelector('#subject').checkValidity()")
        click("[role=tab]:nth-child(2)")
        return "Pack lunch" not in text("ol")
    if i == 1:
        p.select_option("select", index=1)
        return text("#seats") == "6 seats"
    if i == 2:
        click("#calc")
        return text("#estimate") == "Annual $1008"
    if i == 3:
        click("#digest")
        p.reload()
        return p.is_checked("#digest")
    if i == 4:
        p.fill("#rename input", "Beacon west")
        click("#rename button")
        return text("#team") == "Team: Beacon west"
    if i == 5:
        p.fill("#contact input", "not-an-email")
        click("#contact button")
        return text("#receipt") == "Check email format"
    if i == 6:
        click("#menu")
        return p.is_visible("#teams")
    if i == 7:
        with p.expect_response("**/ping"):
            click("#stats")
        p.wait_for_function(
            "document.querySelector('#analytics').innerText!=='Unavailable'"
        )
        return text("#analytics") == "Analytics ready"
    if i == 8:
        click("#tips")
        p.keyboard.press("Escape")
        return not p.is_visible("dialog")
    if i == 9:
        click("nav a")
        return text("h1") == "Last week"
    p.fill("[type=search]", "zzzz")
    return text("#members") == "No team members found"


def run():
    observations = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        observations["browser"] = browser.version
        for app in APPS:
            for variant in ("a", "b"):
                with target(app, variant) as url:
                    for i in range(1, 11):
                        mobile = (app, i) in (("store", 9), ("console", 6))
                        context = browser.new_context(
                            viewport={"width": 390 if mobile else 1366, "height": 844}
                        )
                        try:
                            page = context.new_page()
                            page.set_default_timeout(5000)
                            page.goto(url)
                            if app == "tasks" and i == 2:
                                button = page.locator("#weekly")
                                before = button.bounding_box()
                                button.dblclick()
                                observations[f"double-{variant}"] = {
                                    "before": before,
                                    "after": button.bounding_box(),
                                    "rows": page.locator("ol")
                                    .inner_text()
                                    .count("Review week"),
                                }
                                page.evaluate("localStorage.clear()")
                                page.reload()
                            observations[f"{app}-{i}-{variant}"] = observe(page, app, i)
                        finally:
                            context.close()
        browser.close()
    write(OUT / "oracle.json", observations)
    truth = json.loads((ROOT / "truth.json").read_text())
    mismatches = [
        k
        for app in APPS
        for i in range(1, 11)
        for v in ("a", "b")
        if observations[k := f"{app}-{i}-{v}"] != (truth[app][i - 1] != v)
    ]
    if mismatches:
        raise RuntimeError(f"Oracle mismatch on {mismatches}")
    print("All 60 application outcomes validated independently")


if __name__ == "__main__":
    run()
