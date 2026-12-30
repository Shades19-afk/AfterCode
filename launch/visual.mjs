import { chromium } from "playwright-core";
import { preview } from "./serve.mjs";
import { mkdirSync } from "node:fs";
const output = "qa/" + (process.argv[2] || "review");
mkdirSync(output, { recursive: true });
const server = await preview();
const browser = await chromium.launch({
  executablePath: process.env.CHROME_BIN || "/usr/bin/chromium",
});
try {
  const page = await browser.newPage({ reducedMotion: "reduce" });
  page.on("pageerror", (e) => console.error(e));
  const snap = async (path, w, h, tag) => {
    await page.setViewportSize({ width: w, height: h });
    await page.goto("http://127.0.0.1:" + server.address().port + path);
    await page.evaluate(() => document.fonts.ready);
    if (path === "/demo/")
      await page.locator("#add").waitFor({ timeout: 3500 });
    if (tag === "share")
      await page.addStyleTag({
        content:
          ".bar nav,#menu,.hero .actions,.quiet,.strip{display:none}.bar{justify-content:center}.hero{min-height:546px;padding:12px 0 65px}.hero h1{margin:30px 0 54px;font-size:115px}",
      });
    await page.screenshot({ path: output + "/" + tag + ".png" });
  };
  for (const [w, h] of [
    [1440, 900],
    [390, 844],
    [320, 640],
  ]) {
    await snap("/", w, h, "hero-" + w);
    await snap("/download/", w, h, "download-" + w);
    await snap("/demo/", w, h, "demo-" + w);
  }
  for (const slug of ["product", "docs", "benchmarks", "how-it-works"])
    await snap("/" + slug + "/", 1440, 900, slug);
  await snap("/", 375, 812, "phone");
  await page.locator("#menu").click();
  await page.screenshot({ path: output + "/menu.png" });
  await snap("/", 1200, 630, "share");
} finally {
  await browser.close();
  server.close();
}
