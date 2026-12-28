"""Independent local outcome probes. Do not import product engines or scoring rules."""

import json
import tempfile
from pathlib import Path
from time import monotonic

from apps import NAMES, broken, host
from playwright.sync_api import sync_playwright


def observe(browser, url, app, root, log):
    data = {}

    def fresh():
        ctx = browser.new_context(
            viewport={"width": 390, "height": 844},
            has_touch=True,
            service_workers="block",
        )
        p = ctx.new_page()
        p.set_default_timeout(4500)
        p.goto(url)
        return p

    p = fresh()
    p.wait_for_timeout(900)
    pkg = json.loads((root / "package.json").read_text(encoding="utf8"))

    def resource(path):
        return p.evaluate(
            "name=>performance.getEntriesByType('resource').filter(e=>e.name.endsWith('/'+name)).map(e=>[e.duration,e.decodedBodySize])",
            path,
        )

    if app == 0:
        data[4] = p.evaluate("document.documentElement.scrollWidth>390")
        data[5] = not p.locator("#help").get_attribute("aria-label")
        data[6] = resource("capacity")[0][0] > 500
        data[7] = p.locator("#notice").bounding_box()["height"] > 200
        data[8] = "build" not in pkg["scripts"]
        data[9] = p.locator("#policy").get_attribute("href") == "#"
        data[10] = p.locator("#cap").inner_text() != "4"
    if app == 1:
        data[4] = (
            p.locator("#limit").evaluate("el=>getComputedStyle(el).color")
            == "rgb(221, 221, 221)"
        )
        data[5] = not p.locator("#cost").get_attribute("aria-label")
        data[6] = len(resource("rates")) != 1
        data[7] = resource("ledger.js")[0][1] > 350000
        data[8] = not (root / "package-lock.json").exists()
        data[9] = "TS2345" in log
        data[10] = p.evaluate("()=>{try{return tax(100)!==8}catch{return true}}")
    if app == 2:
        data[4] = p.locator("img").get_attribute("alt") is None
        data[5] = p.locator("#scan").bounding_box()["height"] < 24
        data[6] = p.locator("img").evaluate("el=>el.naturalWidth>el.clientWidth*3")
        data[7] = (
            p.evaluate("performance.getEntriesByType('navigation')[0].domInteractive")
            > 240
        )
        data[9] = (root / "yarn.lock").exists() and (
            root / "package-lock.json"
        ).exists()
        data[10] = "Missing environment" in log
    if app == 3:
        data[4] = p.locator("[role=button]").evaluate("el=>el.tabIndex") < 0
        p.emulate_media(reduced_motion="reduce")
        data[5] = p.locator("#stamp").evaluate("el=>el.getAnimations().length>0")
        data[6] = resource("cover.png")[0][1] > 512000
        data[7] = resource("paper.css")[0][0] > 200
        data[8] = "ERESOLVE" in log
        data[9] = "no test specified" in pkg["scripts"]["test"]
        data[10] = not p.locator("#format").get_attribute("aria-label")
    p.context.close()
    for n in (1, 2, 3):
        p = fresh()
        if app == 0:
            p.locator("button").nth(n - 1).click()
            if n == 1:
                data[n] = p.locator("#count").inner_text() != "2"
            if n == 2:
                assert p.locator("#slot").inner_text() == "12:00"
                p.reload()
                data[n] = p.locator("#slot").inner_text() != "12:00"
            if n == 3:
                data[n] = p.locator("#clock").inner_text() != "Thursday 11:00"
        if app == 1:
            p.locator("button").nth({1: 0, 2: 2, 3: 1}[n]).click()
            if n == 1:
                data[n] = p.locator("#total").inner_text() != "24"
            if n == 2:
                data[n] = p.locator("tbody tr td:last-child").all_inner_texts() != [
                    "5",
                    "20",
                    "100",
                ]
            if n == 3:
                data[n] = p.locator("#verdict").inner_text() == "Accepted"
        if app == 2:
            p.locator("button").nth(n).click()
            if n == 1:
                data[n] = p.locator(
                    "#bins tbody tr:visible td:first-child"
                ).all_inner_texts() != ["BX", "GN"]
            if n == 2:
                data[n] = p.locator(
                    "#bins tbody tr td:nth-child(2)"
                ).all_inner_texts() != ["North", "West", "East"]
            if n == 3:
                data[n] = p.locator("#ship").is_enabled()
        if app == 3:
            p.locator("button").nth(n - 1).click()
            if n == 1:
                data[n] = p.locator(
                    "#queue tbody td:first-child"
                ).all_inner_texts() != ["F8", "F9"]
            if n == 2:
                begin = monotonic()
                p.wait_for_timeout(650)
                assert monotonic() - begin < 1.2
                data[n] = p.locator("#ocr").inner_text() != "Text ready"
            if n == 3:
                data[n] = "brief.pdf" not in p.locator("#preview").inner_text()
        p.context.close()
    if app == 2:
        p = fresh()
        with p.expect_response(url + "stock") as event:
            p.locator("button").last.click()
        p.locator("#stock tbody td").last.wait_for()
        data[8] = (
            event.value.json()[0]["amount"]
            != p.locator("#stock tbody td").last.inner_text()
        )
        p.context.close()
    return data


def verify_outcomes(output):
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        b = pw.chromium.launch(
            channel=None if Path(pw.chromium.executable_path).exists() else "chrome"
        )
        results = []
        for app, name in enumerate(NAMES):
            for side in (0, 1):
                root = Path(tmp) / (name + str(side))
                with host(root, app, side) as (url, log):
                    data = observe(b, url, app, root, log)
                    results.extend(
                        {
                            "app": name,
                            "side": side,
                            "case": n,
                            "observed": data[n],
                            "assigned": broken(app, side, n),
                        }
                        for n in range(1, 11)
                    )
        b.close()
    output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")
    mismatches = [r for r in results if r["observed"] != r["assigned"]]
    if mismatches:
        raise AssertionError(mismatches)
    print("Oracle verified", len(results), flush=True)
