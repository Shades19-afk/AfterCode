"""Check the exported dashboard or static launch site in a clean browser."""

import sys

from playwright.sync_api import sync_playwright

endpoint = sys.argv[1]
site = "site" in sys.argv
widths = [320, 360, 390, 768, 1024, 1366, 1440, 1920]
pages = (
    [""]
    if site
    else [
        "overview",
        "sample",
        "projects",
        "audit",
        "reports",
        "live",
        "library",
        "auto",
        "nexus",
        "bolt",
        "pixel",
        "pipelines",
        "code",
        "forge",
        "ai",
        "environment",
        "preferences",
        "help",
    ]
)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/chromium")
    p = b.new_page(reduced_motion="reduce")
    p.set_default_timeout(5000)
    issues = []
    p.on("pageerror", lambda e: issues.append(str(e)))
    p.goto(endpoint)
    p.add_script_tag(path="aftercode/pixel/vendor/axe.min.js")
    for route in pages:
        if route:
            p.evaluate("v=>location.hash='/'+v", route)
        p.wait_for_timeout(400)
        p.locator("main").first.wait_for()
        print(route, p.title(), flush=True)
        for w in widths:
            p.set_viewport_size({"width": w, "height": 900})
            p.evaluate("document.body.offsetWidth")
            overflow = p.evaluate(
                """()=>[document.documentElement.scrollWidth,...Array.from(document.querySelectorAll('main button, main select, main input, main a, main textarea')).filter(e=>e.offsetWidth && !e.closest('.mc-canvas, .scroller[aria-label="Product screenshots"]') && e.getBoundingClientRect().right>innerWidth+1).map(e=>e.outerHTML.slice(0,75))]"""
            )
            if overflow[0] > w or len(overflow) > 1:
                issues.append([route, w, overflow[:4]])
            if w in (390, 1440) and route in ("overview", "audit", "sample", ""):
                p.screenshot(path=f"../{route or 'site'}-{w}.png")
        p.set_viewport_size({"width": 1366, "height": 860})
        p.evaluate("document.body.style.zoom='200%'")
        if p.evaluate("document.documentElement.scrollWidth>innerWidth+1"):
            issues.append([route, "200% zoom"])
        p.evaluate("document.body.style.zoom=''")
        if site:
            # Inspect every frame in the horizontally scrolling screenshot rail.
            for link in p.locator(".scroller figure a").all():
                link.scroll_into_view_if_needed()
                link.locator("img").evaluate("el=>el.decode()")
                assert link.evaluate(
                    "el=>el.getBoundingClientRect().left>=0 && el.getBoundingClientRect().right<=innerWidth+1"
                )
            p.locator("#experiment").scroll_into_view_if_needed()
            p.locator("#add").click()
            assert p.locator("#feedback").inner_text().startswith("Failed")
            for n in range(2, 6):
                p.locator("#next").click()
                assert p.locator("#phase").inner_text().startswith(f"0{n}")
                assert p.locator("[data-case][aria-pressed=true]").count() == 1
            p.locator("#add").click()
            assert p.locator("#feedback").inner_text().startswith("Passed")
        for theme in ["dark", "light"] if not site else ["dark"]:
            p.evaluate("t=>document.documentElement.dataset.theme=t", theme)
            v = p.evaluate(
                """async()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}})).violations.map(v=>[v.id,v.nodes.length,v.nodes.slice(0,3).map(n=>[n.target,n.failureSummary.slice(0,120)])])"""
            )
            if v:
                issues.append([route, theme, v])
        if not site:
            if route == "overview":
                p.screenshot(path="../light.png")
            p.evaluate("document.documentElement.dataset.theme='dark'")
    print(
        "font",
        p.evaluate(
            "Array.from(document.fonts).filter(f=>f.status=='loaded').map(f=>f.family)"
        ),
    )
    for issue in issues:
        print(issue)
    assert not issues, len(issues)
