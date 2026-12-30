import { marked } from "marked";
import { json, link, esc, arrow } from "./ui.mjs";
const raw = json("inputs/docs.json");
const md = (name) => raw[name + ".md"].replace(/^# .+\n/, "").trim();
const setup = md("INSTALLATION");
const cut = (from, to) => setup.split(from)[1].split(to)[0];
const paths = {
  INSTALLATION: "getting-started",
  GETTING_STARTED: "first-browser-test",
  USER_GUIDE: "workspaces",
  PRIVACY: "privacy",
  TROUBLESHOOTING: "troubleshooting",
};
const code = (...lines) =>
  "\n\n" + lines.map((x) => "    " + x).join("\n") + "\n\n";
export const articles = [
  [
    "getting-started",
    "Installation",
    `[Download the ZIP](/download/) and extract the entire folder. Work outside the project you want to test.

${setup.split("## Local npm")[0].replace("For source only, run \`npm --prefix web ci\` then \`npm --prefix web run build\` before starting the server.", "")}

## Start the server
From the extracted root with the environment active, run
${code("python -m aftercode.product serve")}
Visit \`http://127.0.0.1:8765/\` in the same machine’s browser. Press Ctrl+C in the server terminal to stop.

## Building from source
The application source ZIP needs Node 24. Run these from the source root after Python setup.
${code("npm --prefix web ci", "npm --prefix web run build")}
## Stop, remove or roll back
${setup.split("## Stop, remove or roll back")[1]}`,
  ],
  [
    "first-project",
    "Your first project",
    `## Start with the sample
Open **Projects → Inspect sample**. Choose **Issues only** to see four warnings across six entries. Expand a warning and read its evidence. Choose **Run again** to compare the result.

## Register your folder
Choose a folder you control. Enter its absolute path in **Projects** and choose **Add & inspect**. This reads source and configuration. It does not execute the project’s scripts.

## Combine checks
Choose **Check my app**. Quick Check is the lightest option. Review the selected modules, input gaps and data access. Add an authorized local URL for browser checks. A complete audit may still contain failures.`,
  ],
  [
    "first-browser-test",
    "Your first browser test",
    `## Try Field notes
${md("GETTING_STARTED")}

## Review a workflow
Point **Live Testing** at your own disposable local service. Save explicit steps in the Test Library. Review every interaction, then approve only the scenario you intend to run. Approve repeats separately.

## Check the outcome
Use **Business Logic** to pair a saved scenario with a rule. Test a visible count change, for example. Missing evidence remains inconclusive. Stop active browser work with its stop control. Closing a tab can leave a job running.`,
  ],
  [
    "first-investigation",
    "Investigate a failure",
    `## Read the first diagnostic
In **Pipelines**, paste this synthetic line and choose **Analyze log**.
${code("src/cart.ts(3,5): error TS2345: Argument of type 'string' is not assignable to parameter of type 'number'.")}
Check the diagnostic location and probable cause before following the suggested action. A log alone cannot prove the underlying defect.

## Follow the evidence
Run the built-in sample from **Audit Centre**. Expand a finding and choose **Investigate with WATSON**. Compare the alternatives with the evidence. Inspect contradictions and missing measurements before deciding what to change.

## Check source
Use **Code Intelligence → Index project** on an authorized repository. Search for a symbol and inspect dependency links and Git changes. Refresh after edits. Review any proposed source sharing separately.`,
  ],
  [
    "workspaces",
    "Workspace guide",
    `## Choose a workspace\n${md("USER_GUIDE")}`,
  ],
  [
    "repairs",
    "Review a proposal",
    `## Eligibility
Select **Repair Proposals** and a registered project. Describe a single defect, file, symbol, expected outcome and regression check. Review the plan. A supported WATSON citation may supply evidence.

## Sharing and isolation
Generation requires an existing local model and separate approvals for source excerpts and isolated preparation. Read the proposed lines and suggested checks. Reject or export only after review.

## Verification limits
Structural checks establish that a candidate could be prepared. No generated candidate runs here. A developer still needs to reproduce the failure and verify the proposed change in a trusted environment. Use history to remove isolated copies when done.`,
  ],
  [
    "models",
    "Local AI and providers",
    `## Local Ollama
The deterministic tools work without a model. For optional AI, activate your Python environment, then install the optional libraries.
${code("python -m pip install -r requirements-ai.txt")}
Start your existing Ollama service with a model you already have. In **AI Settings → Providers**, leave local-only enabled, choose Ollama, verify the loopback address, then select **Test & discover**. Choose an installed model, review its limits and save a profile.

## Routing and budgets
Review per-task routing and usage limits before selecting an inference mode. Keep inference off for tasks that do not need it. The AI Evaluation view in Mission Control uses historical results.

## Optional remote providers
Only enable external access if you want to use your own provider credentials. Use session or supported vault controls. Check the endpoint, reviewed payload and possible charges before any request. Disconnect stored credentials before removing the tool. [Read the privacy guide](/privacy/).`,
  ],
  [
    "cli",
    "CLI and npm",
    `## Python CLI
With the virtual environment active, from the application folder run
${code("python -m aftercode.product doctor --json", "python -m aftercode scan examples/tiny --json")}
For a sanitized local CI log use
${code("python -m aftercode diagnose build.log --json")}
## Install the local tarball
${cut("## Local npm archive", "## VS Code and MCP").replace("--port 8877", "--port 8765")}`,
  ],
  [
    "integrations",
    "VS Code and MCP",
    `## VS Code
${cut("## VS Code and MCP", "## Stop, remove or roll back").trim().replace("For an MCP", "## Connect an MCP client\n\nFor an MCP")}

The available tools are \`environment\` and \`inspect_sample\`. Neither accepts a visitor URL or a project path. Remove the server entry to disconnect it.`,
  ],
  [
    "privacy",
    "Privacy and approvals",
    `## Stored data\n${md("PRIVACY")}\n\n## Security boundary\n${md("SECURITY")}`,
  ],
  [
    "troubleshooting",
    "Troubleshooting",
    `## Resolve a problem\n${md("TROUBLESHOOTING")}`,
  ],
].map(([slug, title, body]) => ({ slug, title, body }));
function render(article) {
  const toc = [];
  const body = marked
    .parse(
      article.body.replace(
        /\]\(([A-Z_]+)\.md\)/g,
        (_, key) => "](/docs/" + paths[key] + "/)",
      ),
    )
    .replace(/<h2>(.*?)<\/h2>/g, (_, text) => {
      const id = text
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/-$/, "");
      toc.push([id, text]);
      return `<h2 id="${id}">${text}</h2>`;
    })
    .replace(
      /<pre>([\s\S]*?)<\/pre>/g,
      (_, block) =>
        `<div class="command"><pre tabindex="0">${block}</pre><button data-copy>Copy</button></div>`,
    )
    .replaceAll(
      "<table>",
      '<div class="table" tabindex="0" role="region" aria-label="Reference table"><table>',
    )
    .replaceAll("</table>", "</table></div>")
    .replace(
      /<a href="http:\/\/127\.0\.0\.1[^"]*">([^<]*)<\/a>/g,
      "<code>$1</code>",
    );
  return { body, toc };
}
const url = (a) => "/docs/" + a.slug + "/";
export const searchIndex = articles.map((a) => ({
  title: a.title,
  url: url(a),
  text: render(a)
    .body.replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " "),
}));
export function docs(a) {
  const i = articles.indexOf(a);
  const { body, toc } = a ? render(a) : { body: "", toc: [] };
  const navigation = articles
    .map(
      (d) =>
        `<a ${d === a ? 'aria-current="page"' : ""} href="${url(d)}">${d.title}</a>`,
    )
    .join("");
  return `<div class="wrap docs"><aside><a href="/docs/" class="label">Documentation</a><label class="search">Search the guides<input id="doc-search" type="search" placeholder="Try “Ollama”"></label><div id="matches" aria-live="polite"></div><details><summary>Browse guides</summary><nav aria-label="Guides">${navigation}</nav></details><nav aria-label="Guides">${navigation}</nav></aside>
 <article><h1>${a ? esc(a.title) : "Documentation"}</h1>
 ${a ? body : `<p class="lead">From your first local check to a reviewed repair.</p>${articles.map((d, n) => `<a class="doc-row" href="${url(d)}"><small>${String(n + 1).padStart(2, "0")}</small> ${d.title}${arrow()}</a>`).join("")}`}
 ${a ? `<div class="pager"><a href="${i ? url(articles[i - 1]) : "/docs/"}">← ${i ? articles[i - 1].title : "All guides"}</a>${i < articles.length - 1 ? link(url(articles[i + 1]), articles[i + 1].title) : link("/product/", "Product")}</div>` : ""}</article>
 <nav class="toc" aria-label="On this page">${toc.length ? "<small>On this page</small>" : ""}${toc.map(([id, text]) => `<a href="#${id}">${text}</a>`).join("")}</nav></div>`;
}
