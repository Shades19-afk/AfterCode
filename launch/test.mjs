import { chromium } from "playwright-core";
import { createRequire } from "node:module";
import { readFileSync, mkdirSync, writeFileSync, existsSync } from "node:fs";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { preview } from "./serve.mjs";
import { features } from "./catalog.mjs";
const require = createRequire(import.meta.url);
const server = await preview();
const base = "http://127.0.0.1:" + server.address().port;
const routes = JSON.parse(readFileSync("dist/routes.json"));
const releases = JSON.parse(readFileSync("inputs/release.json"));
const widths = [320, 375, 390, 768, 1024, 1440, 1920];
const problems = new Set(),
  links = new Set(),
  ids = new Map();
const report = { widths, checks: 0, axe: 0, downloads: [] };
const sha = (path) =>
  createHash("sha256").update(readFileSync(path)).digest("hex");
mkdirSync("qa/final", { recursive: true });
const browser = await chromium.launch({
  executablePath: process.env.CHROME_BIN || "/usr/bin/chromium",
});
try {
  const ctx = await browser.newContext({
    reducedMotion: "reduce",
    hasTouch: true,
    permissions: ["clipboard-read", "clipboard-write"],
  });
  const p = await ctx.newPage();
  const el = (q) => p.locator(q).first();
  const click = (q) => el(q).click();
  const resize = (width) =>
    p.setViewportSize({ width, height: width < 700 ? 812 : 900 });
  p.setDefaultTimeout(5500);
  p.on("pageerror", (e) => problems.add(e.message));
  p.on("console", (m) => {
    if (m.type() === "error") problems.add(m.text() + " " + m.location().url);
  });
  p.on("request", (r) => {
    if (!r.url().startsWith(base + "/"))
      problems.add("Unexpected request " + r.url());
  });
  p.on("response", (r) => {
    if (r.status() >= 400) problems.add(r.status() + " " + r.url());
  });
  const go = async (path) => {
    const response = await p.goto(base + path);
    assert.equal(response.status(), 200, path);
    await p.evaluate(() => document.fonts.ready);
  };
  async function axe(state) {
    if (!(await p.evaluate(() => !!window.axe)))
      await p.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
    const failures = await p.evaluate(async () =>
      (
        await window.axe.run(document, {
          runOnly: {
            type: "tag",
            values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"],
          },
        })
      ).violations.map((v) => [
        v.id,
        v.nodes
          .slice(0, 3)
          .map((n) => n.target.join(" "))
          .join(","),
      ]),
    );
    for (const err of failures) problems.add(state + " " + err.join(" "));
    report.axe++;
  }
  async function layout(label) {
    const issue = await p.evaluate(() => {
      const width = document.documentElement.scrollWidth;
      if (width > innerWidth + 1)
        return (
          "width " +
          width +
          " " +
          Array.from(document.querySelectorAll("main *,header *,footer *"))
            .filter(
              (e) =>
                e.getBoundingClientRect().right > innerWidth + 1 &&
                !e.closest(".ticker,.scroller,.table,pre,code"),
            )
            .slice(-3)
            .map((e) => e.tagName + "." + e.className)
            .join(",")
        );
      const clipped = [
        ...document.querySelectorAll("button,a,input,h1,h2"),
      ].find(
        (e) =>
          e.clientWidth &&
          e.scrollWidth > e.clientWidth + 3 &&
          !e.closest("pre,.table,.scroller") &&
          !e.matches(".bigword,.skip"),
      );
      if (clipped) return "clipped " + clipped.outerHTML.slice(0, 64);
    });
    if (issue) problems.add(label + " " + p.viewportSize().width + " " + issue);
    report.checks++;
  }
  async function download(item) {
    const [dl] = await Promise.all([
      p.waitForEvent("download"),
      click('a[download="' + item.file + '"]'),
    ]);
    assert.equal(dl.suggestedFilename(), item.file);
    const path = await dl.path();
    assert.equal(sha(path), item.sha256);
    assert.equal(readFileSync(path).length, item.bytes);
    assert.equal(sha("inputs/downloads/" + item.file), item.sha256);
    report.downloads.push({ ...item, page: new URL(p.url()).pathname });
  }
  await go("/");
  await download(releases[0]);
  assert.equal(await el("#pause").getAttribute("aria-pressed"), "true");
  await click("#pause");
  assert.equal(await el("#pause").getAttribute("aria-pressed"), "false");
  await click("#pause");
  await click('[data-slide="1"]');
  await p.waitForFunction(
    () => document.querySelector(".scroller").scrollLeft > 0,
  );
  await click('[data-slide="-1"]');
  await resize(375);
  await el("#menu").focus();
  await p.keyboard.press("Enter");
  await el("#directory[open]").waitFor();
  await axe("menu");
  await p.keyboard.press("Escape");
  await p.waitForFunction(() => document.activeElement.id === "menu");
  await el("#menu").tap();
  await click('#directory a[href="/product/"]');
  await p.waitForURL(base + "/product/");
  await p.goBack();
  await p.goForward();
  await el("#feature-search").fill("WATSON");
  assert.ok((await p.locator(".listing:visible").count()) > 0);
  await go("/product/audit/");
  await click("a.local");
  assert.equal(
    await el("#open-guide .solid").getAttribute("href"),
    "http://127.0.0.1:8765/#/audit",
  );
  await axe("guide");
  await p.keyboard.press("Escape");
  await go("/download/");
  for (const item of releases) await download(item);
  await go("/docs/");
  await el("#doc-search").fill("ollama");
  await click('#matches a[href="/docs/models/"]');
  await p.waitForURL(base + "/docs/models/");
  await go("/docs/getting-started/");
  await click("[data-copy]");
  assert.equal(
    await p.evaluate(() => navigator.clipboard.readText()),
    (await el(".command code").textContent()).trim(),
  );
  await go("/benchmarks/");
  await click("[data-mode=inclusive]");
  assert.ok(
    (await el("[data-results=inclusive]").isVisible()) &&
      (await el("[data-results=confirmed]").isHidden()),
  );
  await axe("warnings");
  await go("/integrations/");
  for (const dest of ["audit", "product/environment", "product/overview"]) {
    await click('[data-destination="' + dest + '"]');
    await p.waitForFunction(
      (path) =>
        [...document.images].some(
          (i) => i.getAttribute("src") === path && i.naturalWidth > 0,
        ),
      "/media/" + dest + ".png",
    );
  }
  await go("/demo/");
  for (const scenario of ["note", "profile"]) {
    await resize(scenario === "profile" ? 320 : 390);
    await el("#add").waitFor();
    await click("[data-case=" + scenario + "]");
    for (const fixed of [false, true]) {
      if (scenario === "profile") {
        await click("#fixture form button");
        await click("#refresh");
      } else await click("#add");
      assert.ok(
        (await el("#feedback").textContent()).startsWith(
          fixed ? "Passed" : "Failed",
        ),
      );
      if (!fixed) {
        for (let i = 1; i < 5; i++) {
          await click("#next");
          assert.ok(
            (await el("#phase").textContent()).startsWith("0" + (i + 1)),
          );
          await layout(scenario + i);
          if (i === 3) {
            await click("#prev");
            await click("#next");
          }
        }
      } else {
        await el(".comparison").waitFor();
        await axe("verified-" + scenario);
        await layout(scenario + "-pass");
        if (scenario === "note") {
          await resize(1440);
          await p.evaluate(() =>
            window.scrollTo(
              0,
              document.querySelector("#experiment").offsetTop - 200,
            ),
          );
          await p.screenshot({ path: "qa/final/comparison.png" });
        }
      }
    }
    await click("#replay");
    assert.equal(await el("#variant").textContent(), "Original");
  }
  await p.evaluate(() => document.querySelector("video").play());
  await p.waitForFunction(
    () => document.querySelector("video").currentTime > 0,
  );
  await p.evaluate(() => document.querySelector("video").pause());
  for (const [hash, target] of Object.entries({
    zoom: "product",
    shot: "product",
    tour: "product",
    workflow: "how-it-works",
    faq: "faq",
    install: "download",
    privacy: "privacy",
    transcript: "demo/#transcript",
  })) {
    await p.goto(base + "/#" + hash, { waitUntil: "commit" });
    await p.waitForURL(base + "/" + target + (target.includes("#") ? "" : "/"));
  }
  console.log(
    "Downloads, navigation, keyboard, touch, search, demos, playback and filters passed",
  );
  for (const route of routes) {
    await resize(1440);
    if (route !== "/")
      assert.equal(
        (
          await ctx.request.get(base + route.slice(0, -1), { maxRedirects: 0 })
        ).status(),
        308,
      );
    await go(route);
    assert.equal((await p.reload()).status(), 200);
    await p.evaluate(() => document.fonts.ready);
    assert.equal(await p.locator("h1").count(), 1, route);
    const page = await p.evaluate(() => ({
      links: [
        ...document.querySelectorAll(
          "a[href],link[href],img,script[src],video",
        ),
      ].flatMap((a) => [a.href || a.src, a.poster].filter(Boolean)),
      ids: [...document.querySelectorAll("[id]")].map((a) => a.id),
    }));
    for (const link of page.links) links.add(link);
    ids.set(route, new Set(page.ids));
    await axe(route);
    for (const width of widths) {
      await resize(width);
      await layout(route);
      if (
        width === 375 &&
        ["/", "/docs/", "/download/", "/benchmarks/", "/demo/"].includes(route)
      )
        await axe(route + " mobile");
    }
    await resize(1366);
    await p.evaluate(() => (document.body.style.zoom = "200%"));
    await layout(route + " 200%");
    await p.evaluate(() => (document.body.style.zoom = ""));
    if (problems.size) console.log(route, problems.size, [...problems].at(-1));
  }
  report.links = links.size;
  for (const href of links) {
    const u = new URL(href);
    if (u.origin === base) {
      if (!ids.has(u.pathname) && !existsSync("dist" + u.pathname))
        problems.add("Missing " + href);
      if (
        u.hash &&
        !ids.get(u.pathname)?.has(decodeURIComponent(u.hash.slice(1)))
      )
        problems.add("Bad anchor " + href);
    } else if (
      href !== "https://github.com/Shades19-afk/AfterCode" &&
      !features.some((f) => href === "http://127.0.0.1:8765/#/" + f.route)
    )
      problems.add("Unexpected target " + href);
  }
  const missing = await ctx.request.get(base + "/no-such-page/");
  assert.equal(missing.status(), 404);
  assert.match(await missing.text(), /This path/);
  await p.emulateMedia({ reducedMotion: "no-preference" });
  await go("/");
  await p.waitForFunction(() =>
    document
      .querySelector(".ticker>div")
      .getAnimations()
      .some((a) => a.playState === "running"),
  );
  await p.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter((a) => a.effect.getTiming().iterations === 1)
        .map((a) => a.finished),
    ),
  );
  await p.screenshot({ path: "qa/final/motion.png" });
  report.pages = routes.length;
  report.problems = [...problems];
  writeFileSync("qa/results.json", JSON.stringify(report, null, 2));
  console.log(
    report.pages,
    "pages",
    report.links,
    "targets",
    report.checks,
    "layout checks",
    report.axe,
    "axe scans",
    report.problems,
  );
  assert.equal(problems.size, 0);
} finally {
  await browser.close();
  server.close();
}
