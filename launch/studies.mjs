import { intro, json, link } from "./ui.mjs";
const s = json("inputs/studies.json");
const names = { A: "Automatic", B: "Assisted only", C: "Combined" };
const modes = { confirmed: "Confirmed only", inclusive: "Including warnings" };
const percent = (a, b) =>
  b ? ((a / b) * 100).toFixed(1).replace(/\.0$/, "") + "%" : "—";
const cell = (a, b) =>
  b
    ? `<span class="bar-cell" title="${a} of ${b}"><meter aria-label="${a} of ${b}" min="0" max="${b}" value="${a}"></meter>${a}/${b} · ${percent(a, b)}</span>`
    : "—";
function table(head, rows) {
  return `<div class="table" role="region" aria-label="${head[0]} comparison" tabindex="0"><table><thead><tr>${head.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${row.map((x, i) => (i ? `<td>${x}</td>` : `<th scope="row">${x}</th>`)).join("")}</tr>`).join("")}</tbody></table></div>`;
}
function combined(mode) {
  return table(
    [
      "Method or engine",
      "Recall",
      "Precision",
      "Coverage",
      "False positives",
      "Skipped",
      "Inconclusive",
    ],
    Object.entries(s.integrated).map(([k, item]) => {
      const r = item[mode];
      return [
        names[k] || k,
        cell(r.tp, r.tp + r.fn),
        cell(r.tp, r.tp + r.fp),
        cell(r.tested, 80),
        r.fp,
        r.skipped,
        r.inconclusive,
      ];
    }),
  );
}
const ai = (data, names) =>
  table(
    [
      "Method",
      "First choice correct",
      "Top three",
      "Unsupported claims",
      "Abstained on controls",
    ],
    Object.entries(data).map(([k, r]) => [
      k + " · " + (names?.[k] || r.name),
      cell(...r.top1),
      cell(...r.top3),
      cell(...r.unsupported),
      cell(...r.abstention),
    ]),
  );
const retrieval = {
  A: "Rules",
  B: "Qwen alone",
  C: "Lexical",
  D: "Hybrid",
  E: "Validated hybrid",
};
const topics = [
  [
    "browser",
    "Browser checks",
    `<p>Three synthetic apps, 30 seeded defects and 30 healthy counterparts. Assisted checks reused generated scenarios and added developer expectations. Skipped defects count as misses.</p>
${table(
  [
    "4C method",
    "Recall",
    "Precision",
    "Completed",
    "Skipped",
    "False positives",
  ],
  Object.entries(s.browser).map(([k, r]) => [
    k === "automatic" ? "Automatic" : "Developer-assisted",
    cell(r.tp, r.tp + r.fn),
    cell(r.tp, r.tp + r.fp),
    cell(r.completed, 60),
    r.skipped,
    r.fp,
  ]),
)}
<p>Only 21 of 30 healthy cases completed automatically. All 30 completed with assistance. Perfect precision on a small group of confirmations says little about missed defects.</p>`,
  ],
  [
    "integrated",
    "Integrated audits",
    `<p>Four synthetic apps, 40 defects paired with 40 healthy controls. Automatic includes CI, browser and static probes. Assisted covers 13 reviewed workflows on both variants. Combined reuses both sets of evidence. Engine rows are overlapping contributions.</p>
<div class="switch">${Object.entries(modes)
      .map(
        ([k, label]) =>
          `<button data-mode="${k}" aria-pressed="${k === "confirmed"}">${label}</button>`,
      )
      .join("")}</div>
${Object.entries(modes)
  .map(
    ([k, label]) =>
      `<div data-results="${k}"><h3>${label}</h3>${combined(k)}</div>`,
  )
  .join("")}
<p>Combined checks confirmed 18 of 40 defects. Only 16 pairs distinguished the defective variant from its control. Including warnings raised those counts to 39 and 35 respectively. Two pairs lacked completed healthy controls and two raised alarms on both sides. A dash means the denominator was zero.</p>`,
  ],
  [
    "visual",
    "Visual & performance",
    `<p>Separate controlled experiments. Each paired a seeded issue with a healthy counterpart. Their test sets and criteria differ from the integrated study.</p>
${table(
  ["Study", "Matching alerts", "False positives", "Scope"],
  [
    [
      "PIXEL",
      cell(s.pixel.confirmed + s.pixel.warnings, s.pixel.cases),
      0,
      "22 confirmed · 32 heuristic",
    ],
    [
      "BOLT",
      cell(s.bolt.tp, s.bolt.pairs),
      s.bolt.fp,
      "Local paired performance probes",
    ],
  ],
)}
<p>PIXEL automatically confirmed 22 of 54 seeded issues. The remaining signals need review. BOLT recorded ${s.bolt.incomplete} incomplete samples and a median relative load deviation of ${s.bolt.median_relative_load_mad_pct}% (MAD). Local timing varies by machine.</p>`,
  ],
  [
    "retrieval",
    "Code retrieval",
    `<p>Milestone 6C used 25 answerable cases and seven controls. The lexical search found the target file first in ${s.retrieval.C.file_at_1_3_5[0]}/25 cases, hybrid in ${s.retrieval.D.file_at_1_3_5[0]}/25. Finding a file and explaining a failure are different tests.</p>${ai(s.retrieval, retrieval)}<p>Validation reduced unsupported claims but also discarded useful leads. Claim totals vary because methods can produce different numbers of claims.</p>`,
  ],
  [
    "reasoning",
    "AI investigation",
    `<p>Milestone 6D compared seven methods on 32 answerable synthetic cases and eight controls using recorded Qwen3.5 4B outputs where applicable. A correct top choice matches the labeled mechanism. Lower unsupported-claim rates are preferable.</p>${ai(s.ai)}
${table(
  ["6D method", "Answered", "Withheld on answerable cases"],
  Object.entries(s.ai).map(([k, r]) => [
    k + " · " + r.name,
    cell(...r.coverage),
    r.coverage[1] - r.coverage[0],
  ]),
)}<p>The controls included contradictions, insufficient evidence and healthy outcomes. These small authored cases had no independent human adjudication.</p>`,
  ],
  [
    "repair",
    "Repair proposals",
    `<p>FORGE received a target file and symbol for each of ${s.repair.eligible} eligible objectives. ${s.repair.attempts} primary attempts included retries. Four additional negative inputs were withheld.</p>
${table(
  ["7A study", "Result"],
  [
    ["Structurally accepted", cell(s.repair.retained, s.repair.eligible)],
    ["Functional repair success", "Unmeasured"],
  ],
)}
<p>Eight paired cases retained proposals with and without imports. No generated candidate was executed. Structural acceptance establishes neither a working correction nor regression safety.</p>`,
  ],
];
export const studies =
  intro(
    "Benchmarks / Recorded evidence",
    "What did the<br><em>checks catch?</em>",
    "Internal, synthetic evaluations. Every result belongs to a specific study. No production accuracy estimate is available.",
  ) +
  `<div class="wrap studies"><nav aria-label="Study index">${topics.map(([id, title]) => `<a class="line" href="#${id}">${title}</a>`).join("")}</nav><details open><summary>How to read these results</summary><p>Recall counts detected defects out of seeded defects. Precision counts true alerts out of all positive alerts. Coverage counts cases tested. An abstention withholds a diagnosis. Warnings are review signals. Expand the integrated threshold to see their effect.</p></details>
${topics.map(([id, title, body], i) => `<section class="section" id="${id}"><p class="label">0${i + 1} / Synthetic study</p><h2>${title}</h2>${body}</section>`).join("")}
<h2>Real-world validation</h2><p>No authorized local AFTERFRAME or DocuMind evaluation is recorded for this build. Neither contributes observations here. The fixtures and scoring protocols were developed internally.</p>${link("/studies.json", "View the aggregate data")}</div>`;
