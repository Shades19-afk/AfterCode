import { features, stories, packages, questions } from "./catalog.mjs";
import { readFileSync } from "node:fs";
export const json = (path) => JSON.parse(readFileSync(path, "utf8"));
export const release = json("inputs/release.json");
export const esc = (v) =>
  String(v)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
export const github = "https://github.com/Shades19-afk/AfterCode";
export const arrow = (direction = "right") =>
  `<svg aria-hidden="true" class="arrow ${direction}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 12h17m-8-8 8 8-8 8"/></svg>`;
export const link = (url, label, style = "line", direction = "right") =>
  `<a class="${style}" href="${url}">${label}${arrow(direction)}</a>`;
export const word = `<a aria-label="AfterCode home" class="brand" href="/"><svg aria-hidden="true" viewBox="0 0 48 42"><path d="M1 39 19 3h10L11 39z"/><path d="M17 39l14-28 16 28H36l-5-10-5 10z"/></svg>AfterCode</a>`;
const nav = [
  ["Product", "product"],
  ["How it works", "how-it-works"],
  ["Documentation", "docs"],
  ["Benchmarks", "benchmarks"],
  ["GitHub", github],
  ["Download", "download"],
  ["Interactive demo", "demo"],
  ["Integrations", "integrations"],
  ["Changelog", "changelog"],
  ["Privacy", "privacy"],
  ["FAQ", "faq"],
];
const links = (start, end) =>
  nav
    .slice(start, end)
    .map(
      ([name, path]) =>
        `<a href="${path === github ? path : "/" + path + "/"}">${name}${path === "download" || path === github ? arrow("out") : ""}</a>`,
    )
    .join("");
export const header = `<header><div class="wrap bar">${word}<nav aria-label="Primary">${links(0, 6)}</nav><button id="menu" aria-label="Open menu" aria-expanded="false" aria-controls="directory"><span></span><span></span></button></div></header>
<dialog id="directory" aria-label="Site menu"><div class="wrap"><div class="bar">${word}<button autofocus aria-label="Close menu" id="close">×</button></div><div class="menu-body"><nav aria-label="Explore">${links(0, 6)}</nav><nav aria-label="More pages">${links(6)}</nav></div></div></dialog>`;
export const footer = `<footer><div class="wrap"><div class="foot"><div>${word}<p>Local-first developer tools<br>Version ${release[0].version} · Preview</p></div><nav aria-label="Footer">${links(0, 6)}${links(6)}</nav></div>
<a class="bigword" aria-label="AfterCode home" href="/">${[..."AfterCode"].map((c) => `<span aria-hidden="true">${c}</span>`).join("")}</a>
<div class="footnote"><span>AfterCode / Local preview</span><a href="#main">Back to top ↑</a></div></div></footer>`;
export const intro = (kicker, title, body) =>
  `<div class="wrap intro"><p class="label">${kicker}</p><h1>${title}</h1><p class="lead">${body}</p></div>`;
const drawing = `<svg class="ink" viewBox="0 0 680 50" preserveAspectRatio="none" fill="none" aria-hidden="true"><path d="M6 39 Q140 15 330 16 C421 15 489 16 496 18 Q384 26 364 37 C430 25 565 18 674 27" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" pathLength="1"/></svg>`;
const download = (item, label) =>
  `<a class="solid" download="${item.file}" href="/downloads/${item.file}">${label}${arrow("down")}</a>`;
const mainDownload = download(release[0], "Download AfterCode");
const local = (route = "overview", label = "Open local dashboard") => {
  if (!features.some((f) => f.route === route))
    throw Error("Unknown workspace");
  return `<a class="local" aria-haspopup="dialog" target="_blank" rel="noopener noreferrer" href="http://127.0.0.1:8765/#/${route}">${label}${arrow("out")}</a>`;
};
export const guide = `<dialog id="open-guide" aria-labelledby="open-title"><form method="dialog"><button aria-label="Close guide">×</button></form><p class="label">Local connection</p><h2 id="open-title">Is AfterCode running?</h2><p>Start the installed dashboard on this computer. The link opens port 8765 in a new tab. If your browser blocks it, copy the address below into a separate tab.</p><code></code><div class="actions"><a class="solid" href="http://127.0.0.1:8765/#/overview" target="_blank" rel="noopener noreferrer">Open dashboard ${arrow("out")}</a><a href="/docs/getting-started/" class="line">Setup guide</a></div></dialog>`;
const photo = (slug) =>
  ["mission", "audit", "pipeline", "failure", "verified"].includes(slug)
    ? "/media/" + slug + ".png"
    : "/media/product/" + slug + ".png";
export const figure = (slug, alt, caption = "") =>
  `<figure class="screen reveal"><a href="${photo(slug)}" target="_blank" rel="noopener" aria-label="Enlarge ${esc(alt)}"><img sizes="(max-width: 1080px) 90vw, 48vw" srcset="/media/thumb/${slug}.webp 760w, ${photo(slug)} 1366w" alt="${esc(alt)}" loading="lazy" width="1366" height="850" src="${photo(slug)}"></a><figcaption>${caption || esc(alt)}<span>${arrow("out")}</span></figcaption></figure>`;
const screen = (f) =>
  figure(
    f.slug === "pipelines"
      ? "pipeline"
      : f.slug === "sample"
        ? "verified"
        : f.slug,
    f.title + " in AfterCode",
    f.slug === "forge"
      ? "Synthetic example · Model response supplied by a test double"
      : f.title + " / " + f.engine,
  );
export const video = `<section class="wrap section" id="recording"><p class="label">Recorded walkthrough / 01:16</p><h2>Watch the <em>actual run.</em></h2><video controls playsinline preload="none" poster="/media/failure.png" aria-label="Silent SCOUT demonstration" aria-describedby="transcript" src="/media/demo.webm"></video><details id="transcript"><summary>Read the walkthrough transcript</summary><p>On Overview, choose Start walkthrough. Review the expected note count and approve one click. Start inspection. SCOUT clicks Add note, then fails to find “1 note”. Expand Step evidence and inspect the screenshot. Review the handler explanation. Approve the corrected fixture and repeat the test. The same assertion passes. Compare both results, reload the saved walkthrough and open Check my app.</p></details></section>`;
const find = (key) => features.find((f) => f.slug === key);
const engineLinks = (keys) =>
  keys.map((key) => link("/product/" + key + "/", find(key).title)).join("");
export const demo = `<section class="lab section" id="demo"><div class="wrap"><p class="label">Interactive demo / Synthetic fixtures</p><h2 class="reveal">Everything looked fine. <br>Until someone <em>clicked it.</em></h2>
<div class="lab-tools"><div class="switch"><button data-case="note" aria-pressed="true">01 / Add a note</button><button data-case="profile" aria-pressed="false">02 / Save a profile</button></div><button id="replay">Replay ↺</button></div>
<div id="experiment"><div class="paper"><div class="label">Field notes <span id="variant">Original</span></div><div id="fixture"><p>Try the sample with JavaScript enabled or watch the <a href="/demo/#recording">recorded workflow</a>.</p></div><p id="feedback" aria-live="polite"></p></div>
<div class="steps"><h3 id="phase" tabindex="-1"></h3><div id="explain"></div><div class="actions"><button class="solid" id="next" hidden>Continue</button><button id="prev" hidden>Back</button></div></div></div>
<p class="fine">The example runs in this tab. Evidence comes from recorded local SCOUT checks. The corrections were supplied with the sample. ${link("/how-it-works/", "How it works")}</p></div></section>`;
const rail = `<section class="wrap section" id="tour"><p class="label">Inside AfterCode</p><div class="pair"><h2>Explore the <em>workspace.</em></h2><div class="switch"><button aria-label="Previous screenshot" data-slide="-1">←</button><button aria-label="Next screenshot" data-slide="1">→</button></div></div><div class="scroller" aria-label="Product screenshots" role="region" tabindex="0">${["audit", "mission", "watson", "evaluation", "code", "forge"].map((s) => screen(find(s))).join("")}</div>${link("/product/", "Explore all tools")}</section>`;
const strip = `<div class="strip"><div class="wrap"><div class="divider"><span>Inside the toolkit</span><button id="pause" aria-label="Pause technology strip" aria-pressed="false">Ⅱ</button></div><div class="ticker"><div>${[0, 1].map((j) => `<div ${j ? 'aria-hidden="true"' : ""}>${["Python", "Playwright", "SQLite", "axe-core", "Ollama", "TypeScript", "Tree-sitter"].map((t) => `<span>${t}</span>`).join("")}</div>`).join("")}</div></div></div></div>`;
const story = (entry, i) => {
  const [first, last, slug, text, related] = entry;
  return `<section class="chapter wrap section" ${i === 0 ? 'id="workflow"' : i === 4 ? 'id="privacy"' : ""}><div class="copy reveal"><p class="label">0${i + 1} / ${find(slug).engine}</p><h2>${first}<br><em>${last}</em></h2><p>${text}</p><div class="actions">${engineLinks([slug, ...related])}</div></div>${screen(find(slug))}</section>`;
};
export const faq = (items) =>
  items
    .map(([q, a]) => `<details><summary>${q}</summary><p>${a}</p></details>`)
    .join("");
export const home = `<section class="hero wrap"><p class="eyebrow">AfterCode <span>/</span> Local-first developer tools</p>
<h1><span><b>You built it.</b></span><span><em>Does it work?${drawing}</em></span></h1>
<p class="lead">Test your application, investigate failures and understand what broke before your users find out.</p>
<div class="actions">${mainDownload}${link("/demo/", "See it in action")}</div>
<div class="quiet">${local()}<span>·</span><a href="/download/">All downloads</a></div></section>
${strip}${demo}${stories.slice(0, 2).map(story).join("")}${rail}${stories
  .slice(2)
  .map((s, i) => story(s, i + 2))
  .join("")}
<section id="faq" class="wrap section pair faq"><h2>Good <em>questions.</em></h2><div>${faq(questions.slice(0, 3))}${link("/faq/", "Read all answers")}</div></section>
<section class="end" id="install"><div class="wrap"><h2 class="reveal">The code is written.<br><em>Now make sure it works.</em></h2><div class="actions">${mainDownload}${link("/docs/", "Explore the documentation")}</div></div></section>`;
export const downloads =
  intro(
    "Download centre / Preview " + release[0].version,
    "Run AfterCode.<br><em>On your machine.</em>",
    "Start with the ZIP for a prebuilt dashboard and Python tools. No API key required.",
  ) +
  `<div class="wrap download-list"><div class="actions">${mainDownload}${link("/docs/getting-started/", "Installation guide")}${local()}</div>
<p class="fine">Windows, macOS and Linux setup · Tested on Linux. Local preview packages. No native installers.</p>
${release
  .map((r, i) => {
    const [title, needs, copy, guide] = packages[r.kind];
    return `<section id="${r.kind}" class="package"><div><p class="label">0${i + 1} / ${r.file.split(".").at(-1)} · ${r.version}</p><h2>${title}</h2><strong>${needs}</strong><p>${copy}</p><div class="actions">${link("/docs/" + guide + "/", "Instructions")}${link("/changelog/", "Release notes & limits")}</div></div><div>${download(r, "Download " + r.file.split(".").at(-1).toUpperCase())}<p>${r.file}<br>${r.bytes.toLocaleString("en-US")} bytes</p><div class="hash"><small>SHA-256</small><code>${r.sha256}</code><button data-copy>Copy checksum</button></div></div></section>`;
  })
  .join(
    "",
  )}<div class="actions">${link("/downloads/SHA256SUMS.txt", "All checksums", "line", "down")}${link("/docs/cli/", "CLI setup")}${link("/docs/troubleshooting/", "Troubleshooting")}</div></div>`;
export const explorer =
  intro(
    "Product / Workspace index",
    "Meet your <em>toolkit.</em>",
    "Start with a task. See its workspace, read a practical example and open it locally when you’re ready.",
  ) +
  `<div class="wrap catalog"><label class="search">Find a tool<input type="search" id="feature-search" placeholder="Try “browser”, “repair” or “SCOUT”"></label><p id="count" role="status"></p>${features.map((f) => `<a class="listing" href="/product/${f.slug}/"><small>${f.engine}</small><h2>${f.title}</h2><span>${f.description}</span>${arrow()}</a>`).join("")}<div class="actions">${link("/integrations/", "Explore VS Code, CLI and MCP")}</div></div>`;
export function product(f) {
  return `<section class="wrap feature"><div><p class="label"><a href="/product/">Product</a> / ${f.engine}</p><h1>${f.title}</h1><p class="lead">${f.description}</p><h2>Try this</h2><p>${f.example}</p><div class="actions">${link("/docs/" + f.guide + "/", "Read guide")}${local(f.route, f.slug === f.route ? "Open in AfterCode" : "Open Audit Centre")}</div><p class="fine">Requires a running local dashboard.</p></div>${screen(f)}</section>`;
}
