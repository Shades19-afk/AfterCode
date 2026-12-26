import { useState } from "react";
import { Download } from "lucide-react";
import { download } from "./scout-types";
import type { Plan } from "./tesla-types";

type Decision = "unreviewed" | "confirmed" | "rejected" | "inconclusive";
type ReviewMap = Record<string, Decision>;
const options: Decision[] = [
  "unreviewed",
  "confirmed",
  "rejected",
  "inconclusive",
];
const evidenceKey = (run: string, index: number) => run + "-" + index;

function findings(p: Plan) {
  const workflows = p.cases.flatMap((c) => {
    const result = p.results[c.id];
    if (!result || result.classification === "verified") return [];
    return [
      {
        key: result.run,
        title: c.purpose,
        signal: result.classification,
        evidence: result.message,
        run: result.run,
      },
    ];
  });
  const baseline = p.baselines.flatMap((b) =>
    b.issues.map((evidence, i) => ({
      key: evidenceKey(b.run, i),
      title: b.url,
      signal: "discovery",
      evidence,
      run: b.run,
    })),
  );
  const warnings = p.pages.flatMap((v, index) =>
    v.warnings.map((evidence, i) => ({
      key: "page-" + index + "-" + i,
      title: v.url,
      signal: "heuristic",
      evidence,
      run: p.baselines.find((b) => b.url === v.url)?.run ?? "",
    })),
  );
  return [...workflows, ...baseline, ...warnings];
}

function buildReport(p: Plan, reviews: ReviewMap) {
  const decisions = findings(p).map((row) => ({
    ...row,
    decision: reviews[row.key] ?? "unreviewed",
  }));
  const workflows = p.cases.map((c) => ({
    id: c.id,
    purpose: c.purpose,
    page: c.scenario.url,
    profile: c.profile,
    expected: p.results[c.id]?.expected ?? c.expected,
    outcome: p.results[c.id]?.classification ?? "not run",
    source:
      p.results[c.id]?.source ??
      (c.review ? "requires expectation" : "inferred"),
    attempts: p.results[c.id]?.attempts ?? [],
  }));
  return {
    id: p.id,
    exportedAt: new Date().toISOString(),
    settings: p.settings,
    coverage: p.coverage,
    decisions,
    workflows,
    discovery: p.baselines,
  };
}
function markdown(r: ReturnType<typeof buildReport>) {
  const rows = [
    "# AfterCode evaluation",
    r.exportedAt,
    "    " + r.settings.url,
    "## Scope",
    "    " + JSON.stringify(r.settings),
    "## Interaction coverage",
    r.coverage.tested +
      " of " +
      r.coverage.eligible +
      " eligible controls reached across " +
      r.coverage.discovered +
      " discovered controls. " +
      r.coverage.verified +
      " workflows verified. " +
      r.coverage.skipped +
      " not run.",
    "## Findings and human decisions",
  ];
  for (const f of r.decisions)
    rows.push(
      "### " + f.signal + " · human review " + f.decision,
      "    " + f.title,
      "    " + f.evidence,
      "    " + f.run,
    );
  rows.push("## Workflow evidence");
  for (const w of r.workflows) {
    rows.push(
      "### " + w.id + " · " + w.outcome,
      "    " + w.purpose + " | " + w.page,
      "    " + w.source + " | " + w.expected,
    );
    for (const a of w.attempts)
      rows.push(
        "    " +
          [
            a.run,
            a.step,
            a.status,
            a.duration + " ms",
            a.message,
            a.screenshot,
            ...a.signals,
          ].join(" | "),
      );
  }
  return rows.join("\n\n");
}

export function useEvaluation(p: Plan) {
  const storageKey = "aftercode:evaluation:" + p.id;
  const [error, setError] = useState("");
  const [reviews, setReviews] = useState<ReviewMap>(() => {
    try {
      return JSON.parse(localStorage.getItem(storageKey) ?? "{}") ?? {};
    } catch {
      return {};
    }
  });
  const report = buildReport(p, reviews);
  function decide(key: string, value: Decision) {
    if (!options.includes(value)) return;
    const next = { ...reviews, [key]: value };
    setReviews(next);
    try {
      localStorage.setItem(storageKey, JSON.stringify(next));
      setError("");
    } catch {
      setError(
        "Browser storage unavailable. Export your decisions before leaving.",
      );
    }
  }
  function review(key: string) {
    const row = report.decisions.find((f) => f.key === key);
    return row ? (
      <label>
        Human review
        <select
          aria-label={"Review " + row.title + " " + row.evidence}
          value={row.decision}
          onChange={(e) => decide(key, e.target.value as Decision)}
        >
          {options.map((o) => (
            <option value={o} key={o}>
              {o[0].toUpperCase() + o.slice(1)}
            </option>
          ))}
        </select>
      </label>
    ) : null;
  }
  const count = report.decisions.filter(
    (f) => f.decision !== "unreviewed",
  ).length;
  const name = "aftercode-evaluation-" + p.id.slice(0, 8);
  const summary = (
    <div className="proposal">
      <section>
        <h2>Evaluation report</h2>
        <button onClick={() => download(name, report)}>
          <Download size={14} />
          Export JSON
        </button>
        <button onClick={() => download(name, markdown(report))}>
          Export Markdown
        </button>
      </section>
      <p role="status">
        {count} of {report.decisions.length} findings reviewed. Open a finding
        to confirm or reject it. Decisions stay in this browser and leave the
        recorded verdict intact.
      </p>
      <p>
        Exports include local URLs, expected text and evidence references.
        Review before sharing.
      </p>
      {error && <p role="alert">{error}</p>}
    </div>
  );
  return {
    summary,
    review,
    baseline: (run: string, i: number) => review(evidenceKey(run, i)),
  };
}
