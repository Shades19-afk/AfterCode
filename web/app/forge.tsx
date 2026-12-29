import { useEffect, useState } from "react";
import { selection, type Choice } from "./model-choice";
import { api } from "./audit-api";
import "./forge.css";

type Target = {
  path: string;
  symbol: string;
  start: number;
  end: number;
  revision: string;
};
type Plan = {
  eligibility: string;
  reason: string;
  automatic: string;
  approval: string;
  target: Target | null;
  steps: string[];
  shared: string[];
  metadata: string[];
  tests: string[];
  related: string[];
  imports: string[];
  evidence: string[];
};
type Investigation = {
  run: string;
  investigation: string;
  category: string | null;
  eligible: boolean;
  reason: string;
  symbol?: string;
  path?: string;
  evidence: string[];
};
type Attempt = {
  input_tokens: number | null;
  output_tokens: number | null;
  latency_ms: number;
  calls: number;
  provider_failures: number;
  reason: string;
};
type Candidate = {
  id: string;
  at: string;
  category: string;
  target: Target;
  run: string;
  investigation: string;
  evidence: string[];
  observed: string;
  expected: string;
  regression: string;
  state: string;
  stages: string[];
  reason: string;
  available: boolean;
  explanation: string;
  risk: string;
  uncertainty: string;
  attempts: Attempt[];
  regenerations: number;
  model: string;
  shared: string[];
  window: number;
  output: number;
  handoff: null | {
    tests: string[];
    workspace: string;
    required_checks: string[];
    integrity: string[];
    proposed: { path: string; sha256: string }[];
  };
};
type Copy = {
  proposal: Candidate;
  original: string;
  proposed: string;
  diff: string;
  stale: boolean;
};
type Library = {
  investigations: Investigation[];
  history: Candidate[];
  categories: string[];
};
const route = "/forge",
  candidatePath = (id: string) => route + "/candidate/" + id;
const reasons = [
  "Wrong behavior",
  "Unrelated change",
  "Too risky",
  "Missing evidence",
  "Prefer another candidate",
];
const initial = {
  path: "",
  symbol: "",
  category: "calculation",
  observed: "",
  expected: "",
  regression: "",
  context: true,
  window: 4096,
  output: 512,
  run: "",
  investigation: "",
};
function comparison(a: string, b: string, start: number) {
  const left = a.split("\n"),
    right = b.split("\n");
  const lengths = Array.from({ length: left.length + 1 }, () =>
    Array(right.length + 1).fill(0),
  );
  for (let i = left.length - 1; i >= 0; i--)
    for (let j = right.length - 1; j >= 0; j--)
      lengths[i][j] =
        left[i] === right[j]
          ? lengths[i + 1][j + 1] + 1
          : Math.max(lengths[i + 1][j], lengths[i][j + 1]);
  const same = [new Set<number>(), new Set<number>()];
  for (let i = 0, j = 0; i < left.length && j < right.length;) {
    if (left[i] === right[j]) {
      same[0].add(i++);
      same[1].add(j++);
    } else if (lengths[i + 1][j] >= lengths[i][j + 1]) i++;
    else j++;
  }
  return [left, right].map((lines, k) => (
    <pre
      key={k}
      tabIndex={0}
      aria-label={k ? "Proposed lines" : "Original lines"}
    >
      {lines.map((line, i) => (
        <span
          key={i}
          className={same[k].has(i) ? "" : k ? "fg-add" : "fg-remove"}
        >
          <i>
            {start + i} {same[k].has(i) ? " " : k ? "+" : "−"}
          </i>
          {line}
          {"\n"}
        </span>
      ))}
    </pre>
  ));
}

function Review({
  p,
  history,
  refresh,
}: {
  p: Candidate;
  history: Candidate[];
  refresh: () => Promise<void>;
}) {
  const [copy, setCopy] = useState<Copy>(),
    [other, setOther] = useState<Copy>(),
    [busy, setBusy] = useState(false),
    [error, fail] = useState(""),
    [reason, choose] = useState(reasons[0]),
    [record, show] = useState("");
  const path = candidatePath(p.id),
    h = p.handoff;
  const choices = history.filter(
    (x) =>
      x.id !== p.id &&
      x.available &&
      x.target.path === p.target.path &&
      x.target.symbol === p.target.symbol &&
      x.target.revision === p.target.revision,
  );
  useEffect(() => {
    let stop = false;
    if (p.available)
      api<Copy>(path)
        .then((x) => {
          if (!stop) setCopy(x);
        })
        .catch((e) => {
          if (!stop) fail(String(e));
        });
    return () => {
      stop = true;
    };
  }, [path, p]);
  async function act(fn: () => Promise<void>) {
    setBusy(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail(String(e));
    } finally {
      setBusy(false);
    }
  }
  async function action(kind: string) {
    if (
      kind === "delete" &&
      !confirm(
        "Permanently delete this isolated copy and its patch? History will remain.",
      )
    )
      return;
    if (kind === "reject") {
      await api(path + "/reject", { reason });
      await refresh();
      return;
    }
    const res = await fetch(
      "/api/audits" + path + (kind === "export" ? "/export" : ""),
      {
        method: kind === "export" ? "POST" : "DELETE",
        headers: { "X-Aftercode": "local" },
      },
    );
    if (!res.ok) throw Error((await res.json()).detail);
    if (kind === "export") {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await res.blob());
      a.download = "forge-" + p.id + ".patch";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    } else await refresh();
  }
  async function evidence(id: string) {
    if (!p.run) {
      show(id === "developer-observation" ? p.observed : p.expected);
      return;
    }
    const r = await api<{
      investigations: {
        id: string;
        records: {
          id: string;
          module: string;
          code: string;
          result: string;
          reliability: string;
          reference: string;
        }[];
      }[];
    }>("/" + p.run);
    const item = r.investigations
      .find((x) => x.id === p.investigation)
      ?.records.find((x) => x.id === id);
    show(
      item
        ? [
            item.module,
            item.code,
            item.result,
            item.reliability,
            item.reference,
          ].join(" · ")
        : "Historical evidence unavailable.",
    );
  }
  return (
    <article className="px-card">
      <div className="ci-bar">
        <small>
          {p.category} / {p.id.slice(0, 10)}
        </small>
        <span className="ci-tag">{p.state}</span>
      </div>
      <h2>
        {p.target.path} · {p.target.symbol}
      </h2>
      <p>{p.stages.join(" → ")}</p>
      {p.reason && <p className="ci-warn">{p.reason}</p>}
      <h4>Reported behavior</h4>
      {p.observed}
      <p>Expected — {p.expected}</p>
      {p.investigation && (
        <small>
          WATSON · {p.investigation} / {p.run}
        </small>
      )}
      <div className="fg-actions">
        {p.evidence.map((id) => (
          <button
            key={id}
            disabled={busy}
            onClick={() => act(() => evidence(id))}
          >
            {id}
          </button>
        ))}
      </div>
      <p role="status">{record}</p>
      <h4>Rationale</h4>
      {p.explanation}
      {copy && (
        <>
          {copy.stale && (
            <p className="ci-warn">
              Stale source or evidence. Export is blocked.
            </p>
          )}
          {choices.length > 0 && (
            <label>
              Compare with another proposal
              <select
                disabled={busy}
                value={other?.proposal.id ?? ""}
                onChange={(e) => {
                  const id = e.target.value;
                  setOther(undefined);
                  if (id)
                    act(async () =>
                      setOther(await api<Copy>(candidatePath(id))),
                    );
                }}
              >
                <option value="">Original source</option>
                {choices.map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.id.slice(0, 10)} · {x.state}
                  </option>
                ))}
              </select>
            </label>
          )}
          <div className="fg-code">
            <strong>
              {other
                ? "Candidate " + other.proposal.id.slice(0, 10)
                : "Original"}
            </strong>
            <strong>Proposal {p.id.slice(0, 10)}</strong>
            {comparison(
              other?.proposed ?? copy.original,
              copy.proposed,
              p.target.start,
            )}
          </div>
          {other && (
            <p>
              Compared proposal · {other.proposal.expected}{" "}
              {other.proposal.risk} {other.stale ? "Stale evidence." : ""}
            </p>
          )}
          <details>
            <summary>Unified diff against original</summary>
            <pre>{copy.diff}</pre>
          </details>
        </>
      )}
      <h4>Regression risk</h4>
      {p.risk}
      <h4>Verification required</h4>
      {(h?.required_checks ?? [p.regression]).map((x, i) => (
        <p key={i}>{x}</p>
      ))}
      <p>Existing test references · {h?.tests.join(", ") || "None located"}</p>
      <p className="ci-warn">{p.uncertainty}</p>
      <details>
        <summary>Integrity, revisions and inference</summary>
        <p>Original SHA-256 · {p.target.revision}</p>
        {h && (
          <>
            <p>
              Workspace · {h.workspace} · {p.available ? "Retained" : "Deleted"}
            </p>
            <p>{h.integrity.join(" · ")}</p>
            {h.proposed.map((x) => (
              <p key={x.path}>
                {x.path} · {x.sha256}
              </p>
            ))}
          </>
        )}
        <p>
          {p.model} · {p.window} context · {p.output} output · {p.regenerations}{" "}
          regenerations
        </p>
        <p>Shared excerpts · {p.shared.join(", ")}</p>
        {p.attempts.map((a, i) => (
          <p key={i}>
            Attempt {i + 1} · {a.calls} calls · {a.latency_ms} ms ·{" "}
            {a.input_tokens ?? "?"} in / {a.output_tokens ?? "?"} out ·{" "}
            {a.provider_failures} provider failures. {a.reason}
          </p>
        ))}
      </details>
      {error && <p role="alert">{error}</p>}
      <fieldset disabled={busy}>
        <div className="fg-actions">
          {copy && !copy.stale && p.state !== "Rejected" && (
            <button onClick={() => act(() => action("export"))}>
              Export patch
            </button>
          )}
          {p.available && (
            <button onClick={() => act(() => action("delete"))}>
              Delete isolated workspace
            </button>
          )}
        </div>
        {p.state !== "Rejected" && (
          <div className="fg-actions">
            <select
              aria-label="Rejection reason"
              value={reason}
              onChange={(e) => choose(e.target.value)}
            >
              {reasons.map((r) => (
                <option key={r}>{r}</option>
              ))}
            </select>
            <button onClick={() => act(() => action("reject"))}>
              Reject proposal
            </button>
          </div>
        )}
      </fieldset>
    </article>
  );
}

function Desk({ project }: { project: number }) {
  const [library, setLibrary] = useState<Library>({
      investigations: [],
      history: [],
      categories: [],
    }),
    [id, pick] = useState(""),
    [q, set] = useState(initial),
    [chosen, choose] = useState<Choice>(),
    [plan, review] = useState<Plan>(),
    [share, allow] = useState(false),
    [prepare, permit] = useState(false),
    [alternatives, count] = useState(1),
    [retries, repeat] = useState(1),
    [busy, work] = useState(""),
    [progress, tick] = useState(""),
    [error, fail] = useState("");
  const selected =
    library.history.find((x) => x.id === id) ?? library.history[0];
  const inv = library.investigations.find(
    (x) => x.investigation === q.investigation,
  );
  const root = route + "/" + project;
  async function refresh() {
    setLibrary(await api<Library>(root + "/library"));
  }
  useEffect(() => {
    refresh().catch((e) => fail(String(e)));
  }, [root]);
  useEffect(() => {
    if (busy !== "Generating") return;
    const t = setInterval(
      () =>
        api<{ stage?: string; candidate?: number; attempt?: number }>(
          root + "/progress",
        )
          .then((r) => {
            if (r.stage)
              tick(
                [
                  r.stage,
                  r.candidate && "candidate " + r.candidate,
                  r.attempt && "attempt " + r.attempt,
                ]
                  .filter(Boolean)
                  .join(" · "),
              );
          })
          .catch(() => tick("Waiting for the generation response")),
      600,
    );
    return () => clearInterval(t);
  }, [busy, root]);
  function reset() {
    review(undefined);
    allow(false);
    permit(false);
    fail("");
  }
  function edit(change: Partial<typeof initial>) {
    reset();
    set({ ...q, ...change });
  }
  async function submit(generate: boolean) {
    work(generate ? "Generating" : "Reviewing");
    tick("");
    fail("");
    const objective = { ...q, project };
    try {
      if (generate && plan) {
        const result = await api<{ candidates: Candidate[] }>(
          route + "/generate",
          {
            objective,
            approval: plan.approval,
            selection: chosen?.handle ?? "",
            prepare,
            share,
            alternatives,
            retries,
          },
        );
        pick(result.candidates[0].id);
        reset();
        await refresh();
        document.getElementById("fg-history")?.focus();
      } else {
        reset();
        review(await api<Plan>(route + "/plan", objective));
      }
    } catch (e) {
      reset();
      fail(String(e));
    } finally {
      work("");
    }
  }
  return (
    <>
      <div className="px-card">
        <div className="ci-bar">
          <h2>Repair objective</h2>
          <span className="ci-status">Original stays read-only</span>
        </div>
        <p>
          Index application files in Code Intelligence first. CSS needs a
          relative path and a unique selector. Use plain language without code,
          secrets or URLs.
        </p>
        <fieldset disabled={!!busy}>
          <div className="px-line">
            <label>
              Source of evidence
              <select
                value={q.investigation}
                onChange={(e) => {
                  const x = library.investigations.find(
                    (r) => r.investigation === e.target.value,
                  );
                  reset();
                  set({
                    ...initial,
                    category: x?.category ?? initial.category,
                    run: x?.run ?? "",
                    investigation: x?.investigation ?? "",
                  });
                }}
              >
                <option value="">Developer request</option>
                {library.investigations.map((x) => (
                  <option key={x.investigation} value={x.investigation}>
                    {x.eligible ? "Eligible for review" : "Withheld"} ·{" "}
                    {x.category ?? "Unknown"} · {x.investigation.slice(0, 10)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Repair category
              <select
                disabled={!!inv}
                value={q.category}
                onChange={(e) => edit({ category: e.target.value })}
              >
                {library.categories.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
          </div>
          {inv ? (
            <p className={inv.eligible ? "" : "ci-warn"}>
              {inv.reason} {inv.path} {inv.symbol} {inv.evidence.join(" · ")}
            </p>
          ) : (
            <div className="px-line">
              <label>
                Relative file
                <input
                  value={q.path}
                  maxLength={400}
                  placeholder="src/cart.ts"
                  onChange={(e) => edit({ path: e.target.value })}
                />
              </label>
              <label>
                Symbol or selector
                <input
                  value={q.symbol}
                  maxLength={128}
                  placeholder="subtotal"
                  onChange={(e) => edit({ symbol: e.target.value })}
                />
              </label>
            </div>
          )}
          <div className="px-line">
            {(["observed", "expected", "regression"] as const).map((k, i) => (
              <label key={k}>
                {
                  [
                    "Reproduction and observed failure",
                    "Intended behavior",
                    "Regression check and pass condition",
                  ][i]
                }
                <input
                  value={q[k]}
                  maxLength={300}
                  onChange={(e) => edit({ [k]: e.target.value })}
                />
              </label>
            ))}
          </div>
          <div className="px-line">
            <button
              type="button"
              onClick={async () => {
                try {
                  const c = await selection("forge", true);
                  if (c.profile.context < 2048)
                    throw Error("FORGE needs at least 2048 context tokens.");
                  choose(c);
                  edit({
                    window: Math.min(4096, c.profile.context),
                    output: Math.min(1024, c.profile.output),
                  });
                } catch (e) {
                  fail(String(e));
                }
              }}
            >
              Use AI Settings
            </button>
            {chosen && (
              <button
                type="button"
                onClick={() => {
                  choose(undefined);
                  reset();
                }}
              >
                Use manual settings
              </button>
            )}
          </div>
          <details
            onChange={() => {
              allow(false);
              permit(false);
            }}
          >
            <summary>
              Local {chosen?.profile.model ?? "Qwen"} settings · {alternatives}{" "}
              candidate
              {alternatives === 1 ? "" : "s"} · {retries} retries
            </summary>
            <div className="px-line">
              <label>
                Context tokens
                <input
                  type="number"
                  min={2048}
                  max={Math.min(4096, chosen?.profile.context ?? 4096)}
                  value={q.window}
                  onChange={(e) => edit({ window: +e.target.value })}
                />
              </label>
              <label>
                Output tokens
                <input
                  type="number"
                  min={128}
                  max={Math.min(1024, chosen?.profile.output ?? 1024)}
                  value={q.output}
                  onChange={(e) => edit({ output: +e.target.value })}
                />
              </label>
              <label>
                Candidates
                <select
                  value={alternatives}
                  onChange={(e) => count(+e.target.value)}
                >
                  <option>1</option>
                  <option>2</option>
                </select>
              </label>
              <label>
                Retries per candidate
                <select
                  value={retries}
                  onChange={(e) => repeat(+e.target.value)}
                >
                  <option>0</option>
                  <option>1</option>
                </select>
              </label>
            </div>
            <label>
              <input
                type="checkbox"
                checked={q.context}
                onChange={(e) => edit({ context: e.target.checked })}
              />{" "}
              Include related excerpts, import names and test paths within
              budget
            </label>
          </details>
          <button
            disabled={!!inv && !inv.eligible}
            onClick={() => submit(false)}
          >
            Review eligibility
          </button>
          {plan && (
            <div className="fg-plan">
              <span className="ci-tag">{plan.eligibility}</span>
              <p>
                {plan.reason} {plan.automatic}.
              </p>
              {plan.target && (
                <>
                  <strong>
                    {plan.target.path} · {plan.target.symbol} · lines{" "}
                    {plan.target.start}–{plan.target.end}
                  </strong>
                  <p>Revision · {plan.target.revision}</p>
                  <ol>
                    {plan.steps.map((s) => (
                      <li key={s}>{s}</li>
                    ))}
                  </ol>
                  <p>Evidence · {plan.evidence.join(", ")}</p>
                  <p>
                    Excerpts for {chosen?.profile.model ?? "Qwen"} ·{" "}
                    {plan.shared.join(", ")}.{" "}
                    {plan.metadata.includes("imports") &&
                      "Imports · " + plan.imports.join(", ")}{" "}
                    {plan.metadata.includes("test_paths") &&
                      "Test paths included."}
                  </p>
                  <p>
                    Additional files in copy ·{" "}
                    {[...plan.tests, ...plan.related].join(", ") || "None"}
                  </p>
                  <label>
                    <input
                      type="checkbox"
                      checked={share}
                      onChange={(e) => allow(e.target.checked)}
                    />{" "}
                    Share these excerpts, metadata and symptom with local
                    {chosen?.profile.model ?? "qwen3.5:4b"} for up to{" "}
                    {alternatives * (1 + retries)} calls
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={prepare}
                      onChange={(e) => permit(e.target.checked)}
                    />{" "}
                    Prepare isolated copies. No execution or changes to
                    originals.
                  </label>
                  <button
                    className="primary"
                    disabled={!share || !prepare}
                    onClick={() => submit(true)}
                  >
                    Generate proposal
                  </button>
                </>
              )}
            </div>
          )}
        </fieldset>
        <div role="status">
          {busy && (
            <>
              <progress />
              {progress || busy + "…"}
            </>
          )}
        </div>
        {error && <p role="alert">{error}</p>}
      </div>
      <div className="ci-bar">
        <h2 id="fg-history" tabIndex={-1}>
          Candidate history · {library.history.length}
        </h2>
        <button
          disabled={!!busy}
          onClick={() => refresh().catch((e) => fail(String(e)))}
        >
          Refresh history
        </button>
      </div>
      <p>
        Up to 32 copies across projects. Delete copies individually to release
        space. The latest 200 inactive reports remain local.
      </p>
      {selected ? (
        <div className="ci-split">
          <div className="ci-results">
            {library.history.map((x) => (
              <button
                key={x.id}
                className="ci-hit"
                aria-pressed={x === selected}
                onClick={() => pick(x.id)}
              >
                <span>
                  {x.target.symbol} · {x.id.slice(0, 8)}
                  <small>{new Date(x.at).toLocaleString()}</small>
                </span>
                <strong>{x.state}</strong>
              </button>
            ))}
          </div>
          <Review
            key={selected.id + selected.state + selected.available}
            p={selected}
            history={library.history}
            refresh={refresh}
          />
        </div>
      ) : (
        <div className="empty">No proposals for this project yet.</div>
      )}
    </>
  );
}

export default function Forge({
  projects,
  current,
}: {
  projects: { id: number; path: string }[];
  current: number;
}) {
  const [key, choose] = useState(current);
  const project = projects.find((x) => x.id === key) ?? projects[0];
  return (
    <main className="pixel centre ci fg">
      <div className="px-head">
        <div>
          <small>FORGE / LOCAL REVIEW</small>
          <h1>Repair Proposals</h1>
        </div>
        {project && (
          <select
            aria-label="Repair project"
            value={project.id}
            onChange={(e) => choose(+e.target.value)}
          >
            {projects.map((x) => (
              <option value={x.id} key={x.id}>
                {x.path}
              </option>
            ))}
          </select>
        )}
      </div>
      {project ? (
        <Desk key={project.id} project={project.id} />
      ) : (
        <div className="empty">
          Register an authorized folder in Projects to begin.
        </div>
      )}
    </main>
  );
}
