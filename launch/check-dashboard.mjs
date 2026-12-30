// Explicit integration check only. Start an isolated preview server first.
import assert from "node:assert/strict";
import { chromium } from "playwright-core";
import { features } from "./catalog.mjs";
import { preview } from "./serve.mjs";
const server = await preview();
const browser = await chromium.launch({
  executablePath: process.env.CHROME_BIN || "/usr/bin/chromium",
});
try {
  const ctx = await browser.newContext({ reducedMotion: "reduce" });
  const page = await ctx.newPage();
  const blocked = [];
  await ctx.route("**/*", (route) => {
    const req = route.request();
    if (req.method() !== "GET" || new URL(req.url()).hostname !== "127.0.0.1") {
      blocked.push(req.method() + " " + req.url());
      return route.abort();
    }
    return route.continue();
  });
  for (const item of features) {
    await page.goto(
      "http://127.0.0.1:" +
        server.address().port +
        "/product/" +
        item.slug +
        "/",
    );
    await page.locator("a.local").click();
    const [dashboard] = await Promise.all([
      page.waitForEvent("popup"),
      page.locator("#open-guide a.solid").click(),
    ]);
    assert.equal(dashboard.url(), "http://127.0.0.1:8765/#/" + item.route);
    const name = features.find((f) => f.slug === item.route).title;
    await dashboard.waitForFunction(
      (expected) =>
        document.querySelector(".frame .title")?.textContent === expected,
      name,
      { timeout: 5000 },
    );
    await dashboard.close();
    console.log(item.slug, "→", name);
  }
  assert.deepEqual(blocked, []);
} finally {
  await browser.close();
  server.close();
}
