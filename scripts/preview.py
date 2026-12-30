"""Check preview lifetime during a real approved, disposable SCOUT workflow."""

import sys
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

origin = sys.argv[1]
assert urlsplit(origin).hostname == "127.0.0.1"
url = origin + "/api/audits/workspace/sample/broken/"
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page()
    r = p.request.post(
        origin + "/api/audits",
        headers={"X-Aftercode": "local"},
        data={
            "url": url,
            "modules": ["SCOUT"],
            "approved": True,
            "repeat": True,
            "scenario": {
                "name": "Add a note",
                "url": url,
                "steps": [
                    {"action": "click", "target": "Add note"},
                    {"action": "assert_text", "value": "1 note", "timeout_ms": 5000},
                ],
            },
        },
    )
    assert r.ok, r.text()
    key = r.json()["id"]
    p.goto(origin + "/#/audit/" + key)
    p.get_by_role("button", name="Expand tasks").click()
    img = p.locator(".mc-preview img")
    img.wait_for(timeout=18000)
    img.evaluate("i=>i.decode()")
    src = img.get_attribute("src")
    assert src
    p.locator(".centre progress").wait_for(state="detached")
    expect(img).to_have_count(0)
    assert p.request.get(origin + src).status == 204
    entries = p.evaluate(
        "performance.getEntriesByType('resource').filter(e=>e.name.includes('/frame/')).map(e=>e.decodedBodySize)"
    )
    print("Sample preview response sizes", entries)
    assert sum(entries) > 0
    b.close()
