import { useState, useEffect } from "react";
import {
  ScanSearch,
  ArrowRight,
  Network,
  Clock3,
  ChevronRight,
} from "lucide-react";
import type { Report } from "./audit-results";
import { api } from "./audit-api";
import { SourceLinks, type SourceContext } from "./intelligence";
import { defaults, InferenceFields } from "./mission-settings";
import "./watson.css";

type RecordItem = {
  id: string;
  module: string;
  code: string;
  condition: string;
  reliability: string;
  result: string;
  reference: string;
  artifacts: string[];
  at: string;
  clock: string;
  location: string;
  profile: string;
  workflow: string;
  component: string;
  path: string;
  metric: string;
  value: number | null;
  stage: string;
  occurrences: number;
};
type Hypothesis = {
  cause: string;
  support: string[];
  contradictions: string[];
  confidence: string;
  component: string;
  explanation: string;
  beginner: string;
  location: string;
  verification: string[];
  alternatives: string[];
  missing: string[];
  limitations: string;
  inspect: string;
  remediation: string;
  side_effects: string;
  origin: string;
};
type Decision = {
  strategy: string;
  routing: string[];
  confidence: string;
  ranking: number[];
  claims: {
    category: string;
    cause: string | null;
    evidence: string[];
    observation: string;
    support: string;
    confidence: string;
    source?: SourceContext["matches"][number];
    contradictions: string[];
    missing: string[];
    alternatives: string[];
    reason: string;
    verify: string;
    retained: boolean;
  }[];
  handoff: {
    candidate: string | null;
    withheld: string[];
    verification: string;
    confirmed: string[];
  };
};
export type Investigation = {
  decision?: Decision | null;
  source?: SourceContext | null;
  id: string;
  at: string;
  run: string;
  mode: string;
  findings: string[];
  records: RecordItem[];
  links: { left: string; right: string; relation: string; reason: string }[];
  unrelated: string[];
  hypotheses: Hypothesis[];
  confidence: string;
  next_step: string;
  gaps: string[];
  usage: {
    provider: string;
    model: string;
    calls: number;
    input_tokens: number | null;
    output_tokens: number | null;
    latency_ms: number;
    cached: boolean;
    fallback: string;
    rejected: number;
    included: number;
  };
  duration_ms: number;
  feedback: string | null;
};
export const initial = {
  mode: "quick",
  strategy: "legacy",
  second: false,
  useAI: false,
  useCode: false,
  query: "",
  topK: 5,
  sendCode: false,
  externalCode: false,
  inference: { ...defaults.inference, model: "qwen3.5:4b" },
};
type Config = typeof initial;
export function withoutConsent(c: Config) {
  return {
    ...c,
    second: false,
    sendCode: false,
    externalCode: false,
    inference: { ...c.inference, share: false, external: false },
  };
}
export function optionsPayload(c: Config, project?: number | null) {
  const assist = c.mode !== "quick" && c.useAI;
  return c.mode === "off"
    ? null
    : {
        mode: c.mode,
        strategy: c.strategy,
        second_opinion: !!(
          c.second &&
          assist &&
          c.useCode &&
          project &&
          c.sendCode &&
          !c.inference.retries
        ),
        source:
          project && c.useCode
            ? {
                project,
                query: c.query,
                top_k: c.topK,
                share: assist && c.sendCode,
                external: assist && c.externalCode,
              }
            : null,
        inference: c.mode !== "quick" && c.useAI ? c.inference : null,
      };
}
export function Options({
  value: c,
  set,
  auto = false,
  project,
}: {
  value: Config;
  set: (v: Config) => void;
  auto?: boolean;
  project?: number | null;
}) {
  return (
    <section className="wt-options">
      <div className="mc-line">
        <label>
          {auto ? "WATSON after audit" : "Investigation mode"}
          <select
            value={c.mode}
            onChange={(e) =>
              set(
                withoutConsent({
                  ...c,
                  mode: e.target.value,
                  strategy:
                    c.strategy === "ai" && e.target.value === "quick"
                      ? "deterministic"
                      : c.strategy,
                  useAI: e.target.value === "quick" ? false : c.useAI,
                }),
              )
            }
          >
            {auto && <option value="off">Off</option>}
            <option value="quick">Quick · local rules</option>
            <option value="standard">Standard · one lead</option>
            <option value="deep">Deep · ranked alternatives</option>
          </select>
        </label>
        {c.mode !== "off" && (
          <label>
            Investigation strategy
            <select
              value={c.strategy}
              onChange={(e) => {
                const strategy = e.target.value;
                const needsSource = [
                  "lexical",
                  "hybrid",
                  "fusion",
                  "structural",
                ].includes(strategy);
                set(
                  withoutConsent({
                    ...c,
                    strategy,
                    mode:
                      strategy === "ai" && c.mode === "quick" ? "deep" : c.mode,
                    useAI:
                      strategy === "ai" ||
                      (strategy !== "deterministic" && c.useAI),
                    useCode: strategy !== "ai" && (needsSource || c.useCode),
                    inference:
                      c.inference.kind === "ollama"
                        ? c.inference
                        : { ...initial.inference },
                  }),
                );
              }}
            >
              <option value="legacy">Original WATSON</option>
              <option value="deterministic">Deterministic only</option>
              <option value="ai">AI without retrieval</option>
              <option disabled={!project} value="lexical">
                Lexical retrieval
              </option>
              <option disabled={!project} value="structural">
                Structural retrieval
              </option>
              <option disabled={!project} value="hybrid">
                Hybrid retrieval
              </option>
              <option disabled={!project} value="fusion">
                Reciprocal rank fusion
              </option>
              <option value="validated">Evidence validation</option>
              <option value="adaptive">Adaptive investigation</option>
            </select>
          </label>
        )}
        {c.strategy !== "deterministic" &&
          ["deep", "standard"].includes(c.mode) && (
            <label>
              <input
                type="checkbox"
                checked={c.useAI}
                disabled={c.strategy === "ai"}
                onChange={(e) =>
                  set(withoutConsent({ ...c, useAI: e.target.checked }))
                }
              />
              Use AI for WATSON
            </label>
          )}
      </div>
      {!!project && c.mode !== "off" && c.strategy !== "ai" && (
        <>
          <label>
            <input
              type="checkbox"
              checked={c.useCode}
              disabled={["lexical", "structural", "hybrid", "fusion"].includes(
                c.strategy,
              )}
              onChange={(e) =>
                set(withoutConsent({ ...c, useCode: e.target.checked }))
              }
            />
            Retrieve evidence from this project's local index
          </label>
          {c.useCode && (
            <div className="px-review">
              <small>
                Build the index in Code Intelligence first. Only the registered
                audit project is eligible.
              </small>
              <div className="px-line">
                <label>
                  Additional symptom or stack location
                  <input
                    maxLength={320}
                    value={c.query}
                    onChange={(e) =>
                      set({
                        ...c,
                        query: e.target.value,
                        sendCode: false,
                        externalCode: false,
                      })
                    }
                  />
                </label>
                <label>
                  Source matches
                  <input
                    required
                    type="number"
                    min={1}
                    max={10}
                    value={c.topK}
                    onChange={(e) =>
                      set({
                        ...c,
                        topK: +e.target.value,
                        sendCode: false,
                        externalCode: false,
                      })
                    }
                  />
                </label>
              </div>
            </div>
          )}
        </>
      )}
      {optionsPayload(c)?.inference && (
        <div className="px-review">
          <p>
            {c.useCode && project
              ? "Review the symptom and source permissions. Sensitive files are filtered heuristically."
              : "Only compact evidence labels and numbers are shared."}{" "}
            Local checks validate returned references. No scripts or repairs
            run.
          </p>
          <InferenceFields
            source={!!(project && c.useCode)}
            localOnly={c.strategy !== "legacy"}
            watson
            ai={c.inference}
            set={(inference) =>
              set({
                ...c,
                inference,
                second: false,
                sendCode: false,
                externalCode: false,
              })
            }
          />
          {!!project && c.useCode && (
            <>
              <label>
                <input
                  type="checkbox"
                  required
                  checked={c.sendCode}
                  onChange={(e) =>
                    set({
                      ...c,
                      sendCode: e.target.checked,
                      externalCode: false,
                    })
                  }
                />
                Share the symptom, relative paths, symbols and selected code
                excerpts with this model for this investigation.
              </label>
              {["validated", "adaptive"].includes(c.strategy) &&
                !c.inference.retries && (
                  <label>
                    <input
                      type="checkbox"
                      checked={c.second}
                      onChange={(e) => set({ ...c, second: e.target.checked })}
                    />
                    Allow one blind local review for ambiguous candidates within
                    the same time limit. Agreement cannot raise confidence.
                  </label>
                )}
              {c.inference.kind === "compatible" && (
                <label>
                  <input
                    type="checkbox"
                    required
                    checked={c.externalCode}
                    onChange={(e) =>
                      set({ ...c, externalCode: e.target.checked })
                    }
                  />
                  I explicitly authorize external transmission of these source
                  excerpts.
                </label>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}

const stamp = (v: string) => new Date(v).toLocaleString();
function local(url: string) {
  return (
    /^\/api\/(?:pixel|bolt|scout\/runs|audits)\/[a-zA-Z0-9_./#-]+$/.test(url) &&
    !url.includes("..")
  );
}
function Details({
  item: r,
  engineer,
}: {
  item: RecordItem;
  engineer: boolean;
}) {
  return (
    <article className="wt-detail">
      <strong>
        {r.module} · {r.code}
      </strong>{" "}
      <span className="wt-tag">{r.reliability}</span>
      <p>{r.condition}</p>
      <small>
        {stamp(r.at)} · {r.clock} {r.profile}
      </small>
      {engineer && (
        <small>
          {[
            r.id,
            r.location,
            r.stage,
            r.metric && r.metric + " = " + r.value,
            r.path && "Path " + r.path,
            r.component && "Component " + r.component,
            r.workflow && "Workflow " + r.workflow,
            r.occurrences > 1 && r.occurrences + " occurrences",
          ]
            .filter(Boolean)
            .join(" · ")}
        </small>
      )}
      <div className="mc-line">
        {local(r.reference) && (
          <a href={r.reference} target="_blank" rel="noreferrer">
            {r.module === "BOLT" ? "Performance evidence" : "Original record"}
          </a>
        )}
        {r.artifacts.filter(local).map((a, i) => (
          <a key={a + i} href={a} target="_blank" rel="noreferrer">
            Screenshot {i + 1}
          </a>
        ))}
      </div>
    </article>
  );
}

function Diagnosis({
  data: d,
  save,
}: {
  data: Investigation;
  save: (s: string) => void;
}) {
  const [engineer, technical] = useState(false),
    [index, pick] = useState(0);
  const h = d.hypotheses[index];
  const [focus, select] = useState(h?.support[0] ?? d.records[0]?.id);
  const record = (key: string) => d.records.find((r) => r.id === key)!;
  const item = record(focus);
  const edges = d.links.filter((e) => [e.left, e.right].includes(focus));
  const u = d.usage;
  const refs = (keys: string[]) =>
    keys.map((k) => (
      <button key={k} aria-pressed={k === focus} onClick={() => select(k)}>
        {engineer ? k + " · " : ""}
        {record(k).module} / {record(k).code}
      </button>
    ));
  const affected = [
    ...new Set(
      d.records
        .filter((r) => r.result === "failure")
        .map(
          (r) =>
            r.module +
            (r.workflow ? " · workflow " + r.workflow.slice(0, 8) : "") +
            (r.profile ? " · " + r.profile : ""),
        ),
    ),
  ];
  return (
    <div className="wt-diagnosis">
      <div className="wt-bar">
        <small>
          {stamp(d.at)} · {d.mode} ·{" "}
          {d.findings.length ? d.findings.length + " selected" : "All findings"}
        </small>
        <div className="mc-line">
          {["Beginner", "Engineer"].map((m, i) => (
            <button
              key={m}
              aria-pressed={engineer === !!i}
              onClick={() => technical(!!i)}
            >
              {m}
            </button>
          ))}
        </div>
      </div>
      {d.decision && (
        <section className="ae-review">
          <small>
            CLAIM REVIEW · {d.decision.strategy} · {d.decision.confidence}
          </small>
          <h3>{d.decision.handoff.candidate ?? "Insufficient information"}</h3>
          <p>{d.decision.handoff.verification}</p>
          {d.decision.routing.map((message, i) => (
            <small key={i}>{message} </small>
          ))}
          {d.decision.claims.map((c, i) => (
            <details key={i}>
              <summary>
                {c.cause ?? c.observation} · {c.support}{" "}
                {c.cause && (c.retained ? "· Retained" : "· Held back")}
              </summary>
              <p>
                {c.observation} · {c.confidence}
              </p>
              <p>{c.reason}</p>
              <div className="mc-line">{refs(c.evidence)}</div>
              {c.source && (
                <p>
                  {c.source.path} · {c.source.symbol} · lines {c.source.start}–
                  {c.source.end} · {c.source.revision.slice(0, 12)}
                </p>
              )}
              {!!c.contradictions.length && (
                <div className="mc-line">
                  Conflicting records {refs(c.contradictions)}
                </div>
              )}
              {!!c.missing.length && (
                <p>Missing evidence · {c.missing.join(" / ")}</p>
              )}
              {!!c.alternatives.length && (
                <p>Alternatives · {c.alternatives.join(" / ")}</p>
              )}
              <p>{c.verify}</p>
            </details>
          ))}
          <details>
            <summary>Repair withheld</summary>
            {d.decision.handoff.withheld.map((m, i) => (
              <p key={i}>{m}</p>
            ))}
          </details>
        </section>
      )}
      <div className="wt-hero">
        <div className="wt-bar">
          <small>
            {h
              ? [
                  d.decision
                    ? "ORIGINAL RULE CANDIDATE"
                    : index === 0
                      ? "PRIMARY LEAD"
                      : "ALTERNATIVE LEAD",
                  index + 1 + " / " + d.hypotheses.length,
                ].join(" · ")
              : "COVERAGE REVIEW"}
          </small>
          <span className="wt-tag">{h?.confidence ?? d.confidence}</span>
        </div>
        <h2>
          {h?.component ??
            (d.source?.leads.length
              ? "Source hypothesis for review"
              : d.decision
                ? "No original rule candidate"
                : "No supported diagnosis")}
        </h2>
        <p>
          {h
            ? engineer
              ? h.explanation
              : h.beginner
            : d.source?.leads.length
              ? "Review the cited source evidence and verification steps below."
              : d.next_step}
        </p>
        {h && engineer && (
          <small>
            {h.origin} · {h.location || "No recorded location"} ·{" "}
            {h.limitations}
          </small>
        )}
        <small>
          {affected.join("  /  ") || "No qualifying failure recorded"}
        </small>
      </div>
      {d.gaps.length > 0 && (
        <p className="wt-gap">Coverage gaps · {d.gaps.join(" / ")}</p>
      )}
      {d.hypotheses.length > 1 && (
        <div className="mc-line" aria-label="Ranked hypotheses">
          {d.hypotheses.map((v, i) => (
            <button
              key={v.cause}
              aria-pressed={i === index}
              onClick={() => {
                pick(i);
                select(v.support[0]);
              }}
            >
              {i + 1} · {v.component}
            </button>
          ))}
        </div>
      )}
      {h && (
        <>
          <div className="mc-line">
            Supporting observations {refs(h.support)}
          </div>
          <div className="mc-line">
            Contradictory evidence{" "}
            {h.contradictions.length ? (
              refs(h.contradictions)
            ) : (
              <small>None recorded in this selection</small>
            )}
          </div>
          <div className="wt-cols" key={index}>
            <div>
              <h4>
                {h.contradictions.length
                  ? "Further investigation"
                  : "Suggested resolution"}
              </h4>
              <p>{h.inspect}</p>
              {!h.contradictions.length && (
                <>
                  <p>{h.remediation}</p>
                  <small>Watch for side effects · {h.side_effects}</small>
                </>
              )}
            </div>
            <div>
              <h4>Verification checklist</h4>
              {h.contradictions.length > 0 && (
                <p className="wt-gap">
                  Reconcile the conflicting results under the same conditions
                  before changing anything.
                </p>
              )}
              {h.verification.map((v) => (
                <label className="wt-check" key={v}>
                  <input type="checkbox" />
                  {v}
                </label>
              ))}
              <small>Still needed · {h.missing.join(" / ")}</small>
            </div>
          </div>
          <p>Another possibility · {h.alternatives.join(" ")}</p>
        </>
      )}
      {item && (
        <div className="wt-cols">
          <section>
            <h4>
              <Network size={16} /> Failure relationships
            </h4>
            <small>
              Choose an observation to explore direct links. Connections are
              review leads.
            </small>
            <div className="wt-graph">
              <div>{refs([focus])}</div>
              <div className="wt-branches">
                {edges.map((e) => (
                  <div className="wt-edge" key={e.left + ":" + e.right}>
                    <small>
                      {e.relation} · {e.reason}
                    </small>
                    {refs([e.left === focus ? e.right : e.left])}
                  </div>
                ))}
              </div>
              {!edges.length && <small>No direct link recorded</small>}
            </div>
            <Details item={item} engineer={engineer} />
            {d.unrelated.length > 0 && (
              <details>
                <summary>Unlinked observations · {d.unrelated.length}</summary>
                <div className="mc-line">{refs(d.unrelated)}</div>
              </details>
            )}
          </section>
          <section>
            <h4>
              <Clock3 size={16} /> Incident timeline
            </h4>
            <small>Index and audit times may differ from event times.</small>
            <ol className="wt-timeline">
              {d.records.map((r) => (
                <li key={r.id}>
                  <button
                    aria-pressed={focus === r.id}
                    onClick={() => select(r.id)}
                  >
                    <span>
                      <small>
                        {new Date(r.at).toLocaleTimeString()} · {r.clock} ·{" "}
                        {r.result === "failure" && r.reliability === "warning"
                          ? "warning"
                          : r.result}
                      </small>
                      {r.module} / {r.code}
                    </span>
                    <ChevronRight size={14} />
                  </button>
                </li>
              ))}
            </ol>
          </section>
        </div>
      )}
      {d.source && <SourceLinks source={d.source} focus={focus} />}
      <div className="wt-stats">
        <strong>
          {u.provider === "disabled"
            ? "Deterministic"
            : u.provider + " · " + u.model}
        </strong>{" "}
        · {d.duration_ms} ms total
        <small>
          {u.calls} calls · {u.latency_ms} ms inference ·{" "}
          {u.input_tokens ?? "—"} input / {u.output_tokens ?? "—"} output tokens
          · {u.included} records in prompt · {u.rejected} rejected{" "}
          {u.cached ? " · local cache" : ""}
        </small>
        {u.fallback && (
          <p className="wt-gap">Deterministic fallback · {u.fallback}</p>
        )}
      </div>
      <div className="mc-line">
        Diagnosis feedback{" "}
        {["useful", "incorrect", "confirmed", "unresolved"].map((s) => (
          <button
            key={s}
            aria-pressed={d.feedback === s}
            onClick={() => save(s)}
          >
            {s}
          </button>
        ))}
      </div>
      <small>
        Stored locally. Feedback does not change confidence or train a model.
      </small>
    </div>
  );
}

export default function Watson({
  report: r,
  focused,
  update,
}: {
  report: Report;
  focused: string;
  update: (r: Report) => void;
}) {
  const [settings, configure] = useState(initial),
    [selection, choose] = useState<string[]>([]),
    [busy, lock] = useState(false),
    [error, say] = useState(""),
    [active, show] = useState(""),
    [before, compare] = useState<Investigation>();
  useEffect(() => {
    if (focused) {
      choose([focused]);
      configure(withoutConsent(initial));
      document
        .querySelector("#watson summary")
        ?.scrollIntoView({ block: "center" });
    }
  }, [focused]);
  const history = r.investigations ?? [],
    d = history.find((d) => d.id === active) ?? history.at(-1);
  const path = "/" + r.id + "/investigations";
  const findings = r.areas.flatMap((a, i) =>
    a.findings.map((f, j) => ({ ...f, key: f.atlas_id ?? "a" + i + "f" + j })),
  );
  async function refresh() {
    update(await api<Report>("/" + r.id));
  }
  async function save(value: string) {
    if (!d) return;
    try {
      await api(path + "/" + d.id + "/feedback", { feedback: value });
      await refresh();
    } catch (e) {
      say(String(e));
    }
  }
  async function compareWith(id: string) {
    compare(undefined);
    if (!id) return;
    try {
      const previous =
        history.find((v) => v.id === id) ??
        (await api<Report>("/" + id)).investigations?.at(-1);
      if (!previous) throw Error("No saved investigation for that audit.");
      compare(previous);
      say("");
    } catch (e) {
      say(String(e));
    }
  }
  return (
    <section className="px-card watson" id="watson">
      <div className="wt-bar">
        <h2>
          <ScanSearch size={22} /> WATSON
        </h2>
        {d && (
          <select
            aria-label="Investigation history"
            value={d.id}
            onChange={(e) => {
              show(e.target.value);
              compare(undefined);
            }}
          >
            {[...history].reverse().map((v) => (
              <option key={v.id} value={v.id}>
                {stamp(v.at)} · {v.mode}
              </option>
            ))}
          </select>
        )}
      </div>
      <small>Investigate saved evidence without rerunning checks.</small>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          lock(true);
          say("");
          try {
            const data = await api<Investigation>(path, {
              ...optionsPayload(settings, r.project),
              findings: selection,
            });
            show(data.id);
            compare(undefined);
            await refresh();
          } catch (e) {
            say(String(e));
          } finally {
            lock(false);
            configure(withoutConsent(settings));
          }
        }}
      >
        <fieldset disabled={busy}>
          {!!findings.length && (
            <details className="mc-row" open={!!focused}>
              <summary>Choose findings · {selection.length || "All"}</summary>
              <div className="wt-selection">
                {findings.map((f) => (
                  <label key={f.key} className="wt-check">
                    <input
                      type="checkbox"
                      disabled={
                        selection.length >= 40 && !selection.includes(f.key)
                      }
                      checked={selection.includes(f.key)}
                      onChange={(e) =>
                        choose(
                          e.target.checked
                            ? [...selection, f.key]
                            : selection.filter((k) => k !== f.key),
                        )
                      }
                    />
                    {f.module} · {f.title} {f.profile} {f.location}
                  </label>
                ))}
              </div>
              <small>
                Choose up to 40 findings and their direct evidence. Leave empty
                for the entire audit.
              </small>
            </details>
          )}
          <Options project={r.project} value={settings} set={configure} />
          <button className="primary">
            {busy ? "Investigating…" : "Investigate"} <ArrowRight size={14} />
          </button>
        </fieldset>
      </form>
      {busy && (
        <button
          onClick={() => api(path + "/cancel", {}).catch((e) => say(String(e)))}
        >
          Cancel investigation
        </button>
      )}
      {error && <p role="alert">{error}</p>}
      {d && (
        <>
          <Diagnosis key={d.id} data={d} save={save} />
          {(r.previous.length > 0 || history.length > 1) && (
            <div className="mc-row">
              <label>
                Compare investigations
                <select
                  value={before?.run === r.id ? before.id : (before?.run ?? "")}
                  onChange={(e) => compareWith(e.target.value)}
                >
                  <option value="">Choose a saved investigation</option>
                  {history
                    .filter((v) => v !== d)
                    .map((v) => (
                      <option key={v.id} value={v.id}>
                        {stamp(v.at)} · {v.mode}
                      </option>
                    ))}
                  {r.previous.map((id) => (
                    <option key={id} value={id}>
                      Earlier compatible audit · {id.slice(0, 8)}
                    </option>
                  ))}
                </select>
              </label>
              {before && (
                <div className="wt-cols">
                  {[before, d].map((v, i) => (
                    <div key={v.id} className="wt-detail">
                      <small>
                        {i ? "Selected" : "Comparison"} · {stamp(v.at)} ·{" "}
                        {v.mode}
                      </small>
                      <strong>
                        {v.hypotheses[0]?.component ?? "No supported diagnosis"}
                      </strong>
                      <p>{v.confidence}</p>
                      <small>
                        {v.findings.length || "All"} findings ·{" "}
                        {v.records.length} records · {v.links.length} links ·{" "}
                        {v.duration_ms} ms · {v.usage.calls} calls
                      </small>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
