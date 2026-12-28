import { useState } from "react";
import { ChartNoAxesCombined, ArrowRight, ChevronDown } from "lucide-react";
import { api } from "./audit-api";
import "./ai-evaluation.css";

type Fraction = [number, number, number | null];
type Metrics = {
  name?: string;
  top1: Fraction;
  top3: Fraction;
  coverage?: Fraction;
  conditional?: Fraction;
  unsupported: Fraction;
  supported?: Fraction;
  citations?: Fraction;
  correct_citations?: Fraction;
  abstention: Fraction;
  healthy_alarms: Fraction;
  false?: Fraction;
  abstained_all?: Fraction;
  review_accuracy?: Fraction;
  overrides?: Fraction;
  median_ms?: number;
  p95_ms?: number;
  mean_inference_ms?: number;
  input_tokens: number;
  output_tokens: number;
  calls: number;
  file_at_1_3_5?: number[];
  function_at_1_3_5?: number[];
  file_mrr?: number;
  function_mrr?: number;
  gained?: number;
  lost?: number;
  interval?: number[];
};
type Hit = [string, string, number?, number?, string?];
type Item = {
  cause: string;
  reason: string;
  support: string;
  observation: string;
  retained: boolean;
  missing: string[];
  contradictions: string[];
  alternatives: string[];
  verify: string;
  evidence: string[];
  source?: Hit;
};
type Claim =
  | [string, string[] | string | null, string | null, string?]
  | { cause: string; support: string[] };
type Replay = {
  id: number;
  target: string | null;
  secondary?: string;
  expected?: string[];
  evidence: string[];
  arms: Record<string, Claim[]>;
  stages?: string[];
  hits?: Hit[];
  outcomes?: Record<string, { hits: Hit[]; stages: string[]; review: Item[] }>;
};
type Study = {
  metrics: Record<string, Metrics>;
  retrieval?: Record<string, Metrics>;
  cases: Replay[];
  peak: Record<string, number>;
  calls?: number;
};
const labels: Record<string, string> = {
  A: "Original rules",
  B: "Qwen alone",
  C: "Lexical",
  D: "Hybrid",
  E: "Validated hybrid",
};
const older: Record<string, string> = {
  ...labels,
  C: "Correlation + Qwen",
  D: "Validated hybrid",
};
const fmt = (v?: Fraction) =>
  v && v[1]
    ? v[0] + "/" + v[1] + " · " + ((100 * v[0]) / v[1]).toFixed(1) + "%"
    : "—";
const bar = (v?: Fraction) =>
  v?.[1] ? (
    <div className="ae-value">
      {fmt(v)}
      <span>
        <i style={{ width: (100 * v[0]) / v[1] + "%" }} />
      </span>
    </div>
  ) : (
    "—"
  );
function claim(c: Claim) {
  if (!Array.isArray(c)) return c.cause + " · " + c.support.join(", ");
  return [c[0], Array.isArray(c[1]) ? c[1].join(", ") : c[1], c[2], c[3]]
    .filter(Boolean)
    .join(" · ");
}
function Results({ study: s, version }: { study: Study; version: string }) {
  const [tab, show] = useState("Accuracy"),
    [number, choose] = useState(0),
    [arm, setArm] = useState(Object.keys(s.metrics).at(-1)!);
  const row = s.cases[number],
    outcome = row.outcomes?.[arm];
  const name = (a: string) =>
    s.metrics[a].name ?? (version === "6B" ? older : labels)[a];
  const retrieval =
    s.retrieval ??
    Object.fromEntries(
      Object.entries(s.metrics).filter(([, m]) => m.file_at_1_3_5),
    );
  const pages: Record<string, string[]> = {
    Accuracy: [
      "Top 1",
      "Top 3",
      "Coverage",
      "Correct when answered",
      "Gained / lost vs A",
    ],
    Evidence: [
      "On-target citations",
      "Supported claims",
      "Unsupported claims",
      "Source review accuracy",
      "Wrong overrides",
    ],
    Abstention: [
      "Appropriate",
      "All abstentions",
      "Healthy alarms",
      "False diagnoses",
    ],
    Inference: [
      "Calls¹",
      "Input tokens",
      "Output tokens",
      "Median ms",
      "p95 ms",
      "Mean ms",
    ],
    Retrieval: [
      "File @1 / 3 / 5",
      "Function @1 / 3 / 5",
      "File MRR",
      "Function MRR",
    ],
  };
  const keys = Object.keys(pages).filter(
    (t) => t !== "Retrieval" || Object.keys(retrieval).length,
  );
  return (
    <>
      <div className="ae-flex">
        <h3>{s.cases.length} controlled cases</h3>
        <small>
          {s.metrics.A.top1[1]} answerable ·{" "}
          {s.cases.length - s.metrics.A.top1[1]} controls and gaps
        </small>
      </div>
      <div className="mc-line">
        {keys.map((k) => (
          <button
            type="button"
            key={k}
            aria-pressed={k === tab}
            onClick={() => show(k)}
          >
            {k}
          </button>
        ))}
      </div>
      <div
        className="ae-scroll"
        tabIndex={0}
        role="region"
        aria-label="Method comparison"
      >
        <table>
          <thead>
            <tr>
              {["Method", ...pages[tab]].map((c) => (
                <th scope="col" key={c}>
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(tab === "Retrieval" ? retrieval : s.metrics).map(
              ([a, m]) => {
                const data =
                  tab === "Accuracy"
                    ? [
                        bar(m.top1),
                        bar(m.top3),
                        fmt(m.coverage),
                        fmt(m.conditional),
                        m.gained === undefined
                          ? "—"
                          : m.gained + " / " + m.lost,
                      ]
                    : tab === "Evidence"
                      ? [
                          fmt(m.correct_citations ?? m.citations),
                          fmt(m.supported),
                          bar(m.unsupported),
                          fmt(m.review_accuracy),
                          fmt(m.overrides),
                        ]
                      : tab === "Abstention"
                        ? [
                            fmt(m.abstention),
                            fmt(m.abstained_all),
                            fmt(m.healthy_alarms),
                            fmt(m.false),
                          ]
                        : tab === "Inference"
                          ? [
                              m.calls,
                              m.input_tokens,
                              m.output_tokens,
                              m.median_ms,
                              m.p95_ms,
                              m.mean_inference_ms,
                            ]
                          : [
                              m.file_at_1_3_5?.join(" / "),
                              m.function_at_1_3_5?.join(" / "),
                              m.file_mrr,
                              m.function_mrr,
                            ];
                return (
                  <tr key={a}>
                    <th scope="row">
                      {s.metrics[a] ? a + " · " + name(a) : a}
                    </th>
                    {data.map((v, i) => (
                      <td key={i}>{v ?? "—"}</td>
                    ))}
                  </tr>
                );
              },
            )}
          </tbody>
        </table>
      </div>
      <small>
        {tab === "Inference" ? (
          <>
            ¹ Shared requests appear under each method that used them.{" "}
            {s.calls ? s.calls + " unique calls. " : ""}Sampled peak working
            sets in MiB ·{" "}
            {Object.entries(s.peak)
              .map(([k, v]) => k.replaceAll("_", " ") + " " + v)
              .join(" · ")}
            . Older studies exclude separate runners.
          </>
        ) : tab === "Retrieval" ? (
          "Counts among " +
          s.metrics.A.top1[1] +
          " answerable cases. MRR uses the first matching chunk within five results."
        ) : tab === "Evidence" ? (
          "A correct citation can accompany the wrong explanation. Review accuracy includes rejected proposals."
        ) : (
          "Each study has its own cases and denominators. A dash means no recorded value or no eligible items."
        )}
      </small>
      <div className="ae-flex ae-divider">
        <h3>Case replay</h3>
        <label>
          Case{" "}
          <select value={number} onChange={(e) => choose(+e.target.value)}>
            {s.cases.map((c, i) => (
              <option key={i} value={i}>
                {c.id} · {c.target ?? "Control or gap"}
              </option>
            ))}
          </select>
        </label>
        <label>
          Method{" "}
          <select value={arm} onChange={(e) => setArm(e.target.value)}>
            {Object.keys(s.metrics).map((a) => (
              <option key={a} value={a}>
                {a} · {name(a)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="ae-grid">
        <article>
          <small>Recorded observations</small>
          {row.evidence.map((text, i) => (
            <p key={i}>{text}</p>
          ))}
          <small>Scoring target</small>
          <p>
            {row.target ?? "Abstain"} {row.expected?.join(" · ")}{" "}
            {row.secondary && " · separate " + row.secondary + " signal"}
          </p>
          <small>Returned candidates</small>
          {Object.entries(row.arms).map(([a, items]) => (
            <div className="ae-candidate" key={a} data-selected={a === arm}>
              <b>{a}</b>
              <span>{items.map(claim).join(" / ") || "Abstained"}</span>
            </div>
          ))}
        </article>
        <article>
          <small>
            {outcome
              ? name(arm)
              : version === "6B"
                ? "Hybrid → validated hybrid"
                : "Hybrid → validated hybrid"}{" "}
            · decision trace
          </small>
          {(outcome?.stages ?? row.stages)?.map((v, i) => (
            <p key={i}>{v}</p>
          ))}
          {outcome?.review.map((v, i) => (
            <details key={i}>
              <summary>
                {v.cause} · {v.retained ? "Retained" : "Held back"}
              </summary>
              <b>{v.support}</b>
              <p>{v.observation}</p>
              <p>{v.reason}</p>
              {v.source && <p>{v.source.slice(0, 4).join(" · ")}</p>}
              <p>Missing · {v.missing.join(" / ")}</p>
              {!!v.contradictions.length && (
                <p>Conflicts · {v.contradictions.join(", ")}</p>
              )}
              {!!v.alternatives.length && (
                <p>Alternatives · {v.alternatives.join(", ")}</p>
              )}
              <p>{v.verify}</p>
            </details>
          ))}
          {!!(outcome?.hits ?? row.hits)?.length && (
            <>
              <small>
                {outcome
                  ? "Retrieved candidates"
                  : "Historical hybrid retrieval"}
              </small>
              <ol>
                {(outcome?.hits ?? row.hits)?.map((h, i) => (
                  <li key={i}>{h.join(" · ")}</li>
                ))}
              </ol>
            </>
          )}
        </article>
      </div>
    </>
  );
}

export default function Evaluation() {
  const [open, toggle] = useState(false),
    [data, set] = useState<Record<string, Study>>(),
    [version, select] = useState("6D"),
    [error, fail] = useState("");
  return (
    <section className="ae-panel">
      <button
        type="button"
        className="ae-open"
        aria-expanded={open}
        onClick={async () => {
          toggle(!open);
          if (open || data) return;
          fail("");
          try {
            const result = await api<Record<string, Study>>("/evaluation");
            set(result);
            select(Object.keys(result).at(-1)!);
          } catch {
            fail(
              "Recorded evaluations unavailable. Close and reopen to retry.",
            );
          }
        }}
      >
        <ChartNoAxesCombined size={18} /> AI Evaluation{" "}
        <ChevronDown size={16} />
      </button>
      {open && (
        <div className="ae-body">
          {error ? (
            <p role="alert">{error}</p>
          ) : data ? (
            <>
              <div className="ae-flex">
                <small>
                  LOCAL STUDIES <ArrowRight size={12} /> RECORDED RESULTS
                </small>
                <div className="mc-line">
                  {Object.keys(data).map((v) => (
                    <button
                      type="button"
                      key={v}
                      aria-pressed={version === v}
                      onClick={() => select(v)}
                    >
                      {v} ·{" "}
                      {v === "6B"
                        ? "WATSON"
                        : v === "6C"
                          ? "Retrieval"
                          : "Attribution"}
                    </button>
                  ))}
                </div>
              </div>
              <Results key={version} study={data[version]} version={version} />
            </>
          ) : (
            <p>Reading saved measurements…</p>
          )}
        </div>
      )}
    </section>
  );
}
