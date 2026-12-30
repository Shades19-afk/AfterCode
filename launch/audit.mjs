import lighthouse from "lighthouse";
import { launch } from "chrome-launcher";
import { mkdirSync, writeFileSync } from "node:fs";
import { preview } from "./serve.mjs";
const server = await preview();
const chrome = await launch({
  chromePath: process.env.CHROME_BIN || "/usr/bin/chromium",
  chromeFlags: [
    "--headless=new",
    "--disable-dev-shm-usage",
    ...(process.env.CHROME_NO_SANDBOX === "1" ? ["--no-sandbox"] : []),
    "--disable-gpu",
  ],
});
try {
  const { lhr } = await lighthouse(
    "http://127.0.0.1:" + server.address().port + "/",
    {
      port: chrome.port,
      logLevel: "error",
      onlyCategories: ["performance", "accessibility", "best-practices", "seo"],
    },
  );
  const result = {
    version: lhr.lighthouseVersion,
    device: lhr.configSettings.formFactor,
    scores: Object.fromEntries(
      Object.entries(lhr.categories).map(([k, v]) => [
        k,
        Math.round(v.score * 100),
      ]),
    ),
    metrics: Object.fromEntries(
      [
        "first-contentful-paint",
        "largest-contentful-paint",
        "total-blocking-time",
        "cumulative-layout-shift",
        "speed-index",
        "total-byte-weight",
      ].map((k) => [k, lhr.audits[k].displayValue]),
    ),
    warnings: lhr.runWarnings,
    issues: Object.values(lhr.audits)
      .filter((a) => a.score !== null && a.score < 0.9)
      .map((a) => [a.id, a.displayValue || a.title]),
  };
  mkdirSync("qa", { recursive: true });
  writeFileSync("qa/lighthouse.json", JSON.stringify(result, null, 2));
  console.log(result);
} finally {
  await chrome.kill();
  server.close();
}
