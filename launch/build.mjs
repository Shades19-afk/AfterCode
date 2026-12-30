import {
  readFileSync,
  writeFileSync,
  mkdirSync,
  existsSync,
  statSync,
  rmSync,
  renameSync,
} from "node:fs";
import { createRequire } from "node:module";
import { createHash } from "node:crypto";
import { dirname } from "node:path";
import {
  header,
  footer,
  guide,
  esc,
  link,
  intro,
  home,
  downloads,
  explorer,
  product,
  faq,
  video,
  demo,
  release,
  json,
  figure,
} from "./ui.mjs";
import { features, questions } from "./catalog.mjs";
import { articles, docs, searchIndex } from "./docs.mjs";
import { studies } from "./studies.mjs";
const require = createRequire(import.meta.url);
const origin = process.env.SITE_ORIGIN || "";
if (
  origin &&
  (!origin.startsWith("https://") || new URL(origin).origin !== origin)
)
  throw Error("Set SITE_ORIGIN to an HTTPS origin without a path");
const stage = "dist.next";
function clear(path) {
  if (!existsSync(path)) return;
  if (!existsSync(path + "/.aftercode-site"))
    throw Error("Unmanaged build directory");
  rmSync(path, { recursive: true });
}
clear(stage);
mkdirSync(stage);
function output(p, data) {
  mkdirSync(dirname(stage + "/" + p), { recursive: true });
  writeFileSync(stage + "/" + p, data);
}
output(".aftercode-site", "Static preview\n");
const copy = (p, dest = p) => output(dest, readFileSync(p));
for (const p of [
  "site.css",
  "share.png",
  "tour.js",
  "demo.js",
  "mark.svg",
  "media/demo.webm",
  "media/failure.png",
  "media/verified.png",
  "media/mission.png",
  "media/pipeline.png",
  "media/audit.png",
])
  copy(p);
for (const f of features) {
  const path = "media/product/" + f.slug + ".png";
  if (existsSync(path)) copy(path);
}
const thumbs = json("media/thumb/index.json");
for (const [key, digest] of Object.entries(thumbs)) {
  if (!/^[a-z]+$/.test(key)) throw Error("Invalid thumbnail name");
  const file = existsSync(stage + "/media/" + key + ".png")
    ? "media/" + key + ".png"
    : "media/product/" + key + ".png";
  if (
    createHash("sha256")
      .update(readFileSync(stage + "/" + file))
      .digest("hex") !== digest
  )
    throw Error("Refresh thumbnails after capturing " + key);
  copy("media/thumb/" + key + ".webp");
}
for (const [name, style, file] of [
  ["instrument-sans", "normal", "sans"],
  ["instrument-sans", "italic", "italic"],
  ["geist-mono", "normal", "mono"],
]) {
  const pkg = "@fontsource-variable/" + name;
  copy(
    require.resolve(pkg + "/files/" + name + "-latin-wght-" + style + ".woff2"),
    file + ".woff2",
  );
  copy(require.resolve(pkg + "/LICENSE"), name + "-LICENSE.txt");
}
const pinned = ["bundle", "npm", "editor", "source"];
if (release.map((x) => x.kind).join() !== pinned.join())
  throw Error("Missing or unexpected release");
for (const r of release) {
  const from = "inputs/downloads/" + r.file;
  if (
    !/^aftercode-[\w.-]+\.(tgz|zip|vsix)$/.test(r.file) ||
    statSync(from).size !== r.bytes ||
    createHash("sha256").update(readFileSync(from)).digest("hex") !== r.sha256
  )
    throw Error("Release mismatch: " + r.file);
  copy(from, "downloads/" + r.file);
}
output(
  "downloads/SHA256SUMS.txt",
  release.map((r) => r.sha256 + "  " + r.file + "\n").join(""),
);
copy("inputs/release.json", "downloads/release.json");
copy("inputs/studies.json", "studies.json");
output("search.json", JSON.stringify(searchIndex));
const handlers = json("inputs/handlers.json");
const evidence = {};
for (const key of ["profile", "note"]) {
  evidence[key] = {};
  for (const variant of ["broken", "fixed"]) {
    const row = json("media/product/" + key + "-" + variant + ".json");
    if (
      row.status !== (variant === "broken" ? "failed" : "passed") ||
      row.steps.at(-1).status !== row.status
    )
      throw Error("Invalid fixture evidence");
    evidence[key][variant] = row.steps.map(
      ({ action, status, duration_ms }) => ({ action, status, duration_ms }),
    );
  }
}
// Only the two reviewed bundled handlers run, with a private, per-example storage substitute.
output(
  "fixtures.js",
  `export const evidence = ${JSON.stringify(evidence)}
export function bind(document,localStorage,fixed,scenario){
const el=id=>document.querySelector('#'+id)
if(scenario==='note'){
${handlers.note}
}else{
${handlers.profile}
}
}`,
);
const template = readFileSync("index.html", "utf8");

const routes = [];
function page(slug, title, body, description) {
  const path = slug ? "/" + slug + "/" : "/";
  for (const [, asset] of body.matchAll(
    /srcset="(\/media\/thumb\/[a-z]+.webp)/g,
  ))
    if (!existsSync(stage + asset)) throw Error("Missing thumbnail " + asset);
  if (routes.includes(path)) throw Error("Duplicate route " + path);
  for (const [, asset] of body.matchAll(/<img [^>]*src="(\/[^"]+)"/g))
    if (!existsSync(stage + asset)) throw Error("Missing image " + asset);
  const data = {
    title: esc(title + " — AfterCode"),
    description: esc(
      description ||
        title +
          ". Explore local-first testing, diagnosis and repair review in AfterCode.",
    ),
    origin,
    canonical:
      origin && slug !== "404"
        ? `<link rel="canonical" href="${origin + path}"><meta property="og:url" content="${origin + path}">`
        : "",
    class: "page-" + (slug.split("/")[0] || "home"),
    header,
    body,
    footer: footer + guide,
  };
  if (slug !== "404") routes.push(path);
  output(
    slug === "404" ? "404.html" : path.slice(1) + "index.html",
    template.replace(/{{(\w+)}}/g, (_, k) => data[k]),
  );
}
page(
  "",
  "You built it. Does it work?",
  home,
  "Test your application, investigate failures and understand what broke before your users find out. Try a real synthetic defect and download the local tools.",
);
page("product", "Explore the product", explorer);
for (const f of features)
  page("product/" + f.slug, f.title, product(f), f.description);
page("download", "Download the local preview", downloads);
page(
  "demo",
  "Interactive demonstration",
  demo.replace('<h2 class="reveal">', "<h1>").replace("</h2>", "</h1>") + video,
);
page("benchmarks", "Benchmarks and limitations", studies);
page("docs", "Documentation", docs());
for (const a of articles) page("docs/" + a.slug, a.title, docs(a));
const workflow = [
  [
    "Reproduce the failure",
    "Set an exact expectation before running anything. In Field notes, one click should change the counter from zero to one. Review the target and approve that interaction.",
    "audit",
    "audit",
  ],
  [
    "Capture evidence",
    "The click completes, yet the text assertion fails. Inspect the screenshot and compare the expected value with the displayed count.",
    "failure",
    "live",
  ],
  [
    "Investigate the cause",
    "In this fixture, the original click handler leaves the text unchanged. For project failures, WATSON can compare possible causes and withhold conclusions when evidence is weak.",
    "watson",
    "watson",
  ],
  [
    "Review a correction",
    "The supplied sample handler sets the count to one. In a separate arithmetic example below, FORGE shows the proposed lines from a test double. No patch was applied.",
    "forge",
    "forge",
  ],
  [
    "Verify the behavior",
    "The same assertion passes on the corrected sample. This verifies one click only. It leaves repeated clicks and persistence untested.",
    "verified",
    "sample",
  ],
];
page(
  "how-it-works",
  "How it works",
  intro(
    "How it works / 05 steps",
    "From a click<br>to <em>evidence.</em>",
    "Follow the Field notes check. Expand a screenshot to inspect the real dashboard.",
  ) +
    workflow
      .map(
        ([title, text, art, id], i) =>
          `<section class="wrap chapter section"><div class="copy"><span class="label">0${i + 1} / ${features.find((f) => f.slug === id).engine}</span><h2>${title}</h2><p>${text}</p>${link("/product/" + id + "/", "Explore the tool")}</div>${figure(art, title, art === "forge" ? "Separate FORGE example · Mocked provider" : art === "watson" ? "Separate example · Dependency warning" : title)}</section>`,
      )
      .join("") +
    `<div class="wrap section">${link("/demo/", "Try the interactive example", "solid")}</div>`,
);
const tiny = json("inputs/tiny.json");
const integrations = [
  [
    "Command line",
    "Inspect a checkout from its own environment or read a sanitized log. Try the tiny project before scanning your own files.",
    "cli",
    "python -m aftercode scan examples/tiny --json",
  ],
  [
    "VS Code",
    "Open Overview, Audit Centre or Environment from the command palette. The extension uses your configured loopback port and cannot launch tests.",
    "integrations",
    "",
  ],
  [
    "MCP",
    "Use a stdio client to inspect local prerequisites or the bundled sample. This preview exposes two read-only tools and accepts no project paths.",
    "integrations",
    '{"name":"inspect_sample","arguments":{}}',
  ],
];
page(
  "integrations",
  "Integrations",
  intro(
    "Integrations",
    "Use your <em>own tools.</em>",
    "Three ways to work alongside the local dashboard.",
  ) +
    integrations
      .map(
        ([title, desc, slug, cmd], i) =>
          `<section class="wrap chapter section"><div class="copy"><small>0${i + 1} / Local preview</small><h2>${title}</h2><p>${desc}</p>${link("/docs/" + slug + "/", "Set up " + title)}</div>${cmd ? `<div class="terminal"><small>Recorded ${title} sample · Selected fields</small><code>${esc(cmd)}</code>${tiny.map((t) => `<p>${t.status} / ${t.check}</p>`).join("")}</div>` : `<div><p>Choose a command to preview its destination.</p><div class="switch">${["overview", "audit", "environment"].map((s, j) => `<button aria-pressed="${!j}" data-destination="${j === 1 ? "audit" : "product/" + s}">${["Overview", "Audit Centre", "Environment"][j]}</button>`).join("")}</div>${figure("overview", "Overview", "Dashboard destination preview")}</div>`}</section>`,
      )
      .join(""),
);
page(
  "privacy",
  "Privacy and data handling",
  intro(
    "Privacy",
    "Your files.<br><em>Your call.</em>",
    "This static site has no analytics or provider calls. Its demo keeps temporary values in memory. Local dashboard links open only after you choose them.",
  ) +
    `<div class="wrap prose">${json("inputs/docs.json")
      ["PRIVACY.md"].split("\n\n")
      .slice(1)
      .map((x) => `<p>${esc(x.split(" See [installation]")[0])}</p>`)
      .join("")}${link("/docs/privacy/", "Security and approvals")}</div>`,
);
page(
  "changelog",
  "Release notes",
  intro(
    "Changelog / Local preview",
    "Version <em>0.12.0</em>",
    "Application revision 591e041. Prepared for local evaluation. No public release or installer has been published.",
  ) +
    `<div class="wrap prose"><h2>What changed</h2><p>Grouped navigation, a guided browser comparison, project history and the Check my app planner bring inspection and audit evidence together. The command-line doctor checks local prerequisites.</p><h2>Known limits</h2><p>Local testing covered Linux with Chromium. Windows setup and native VS Code activation still need validation. Model availability depends on your configuration. No independent repair execution, Docker runner, hosted GitHub sync or automatic application is available.</p><p>The ZIP and tarball contain the same preview runtime with a reduced public document set. The extension opens dashboard links. Python dependencies install separately.</p>${link("/download/", "Download options")}</div>`,
);
page(
  "faq",
  "Frequently asked questions",
  intro(
    "FAQ",
    "Good <em>questions.</em>",
    "What to expect before you install.",
  ) + `<div class="wrap prose">${faq(questions)}</div>`,
);
page(
  "404",
  "Page not found",
  intro(
    "404 / Page not found",
    "This path<br><em>ends here.</em>",
    "Check the address or return to the product.",
  ) +
    `<div class="wrap prose">${link("/", "Back to AfterCode", "solid")}</div>`,
);
output("routes.json", JSON.stringify(routes));
output(
  "robots.txt",
  origin
    ? `User-agent: *\nAllow: /\nSitemap: ${origin}/sitemap.xml\n`
    : "User-agent: *\nDisallow: /\n",
);
output(
  "sitemap.xml",
  `<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${routes.map((p) => `<url><loc>${origin || "http://127.0.0.1:4321"}${p}</loc></url>`).join("")}</urlset>`,
);
clear("dist");
renameSync(stage, "dist");
console.log(
  routes.length,
  "pages plus 404 ·",
  release.length,
  "verified downloads",
);
