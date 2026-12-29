import { useState, useEffect, useCallback, useRef } from "react";
import {
  CodeXml,
  Search,
  GitBranch,
  FileCode2,
  ArrowRight,
  RefreshCw,
} from "lucide-react";
import { selection } from "./model-choice";
import { api } from "./audit-api";
import "./intelligence.css";

type Chunk = {
  id: string;
  symbol: string;
  path: string;
  start: number;
  end: number;
  revision: string;
  kind: string;
  language: string;
  parent: string;
  routes: string[];
  imports: string[];
  exported: boolean;
  reasons?: string[];
  score?: number;
};
type Ref = Pick<
  Chunk,
  "id" | "symbol" | "path" | "start" | "end" | "revision"
> & { evidence: string; project: number; score: number; reasons: string[] };
export type SourceContext = {
  decision: string;
  search_ms: number;
  disagreements: string[];
  matches: Ref[];
  leads: { cause: string; explanation: string; check: string; citation: Ref }[];
};
type Status = {
  progress: { running: boolean; done?: number; total?: number; error?: string };
  state?: {
    at?: string;
    ms: number;
    reused: number;
    parsed: number;
    removed: number;
    skipped: number;
    errors: number;
  };
  files: number;
  symbols: number;
  languages: Record<string, number>;
  stale: boolean;
  git: boolean;
  changed_symbols: Record<string, string[]>;
  history: { commit: string; time: number; paths: string[] }[];
  changes: Record<string, string[]>;
};
type Result = {
  hits: Chunk[];
  total: number;
  stale: boolean;
  semantic: string;
  graph?: {
    nodes: Chunk[];
    edges: { from: string; to: string; kind: string; verified: boolean }[];
  };
};
const code = (project: number) => "/code/" + project;
function reference(c: Chunk, project: number): Ref {
  const { path, symbol, start, end, revision, id } = c;
  return {
    path,
    symbol,
    start,
    end,
    id,
    revision,
    project,
    evidence: "explorer",
    score: c.score ?? 0,
    reasons: c.reasons ?? [],
  };
}
function Excerpt({ entry, mark = 0 }: { entry: Ref; mark?: number }) {
  const [data, set] = useState(""),
    [error, say] = useState("");
  useEffect(() => {
    let stop = false;
    api<{ text: string }>(code(entry.project) + "/excerpt", entry)
      .then((r) => {
        if (!stop) set(r.text);
      })
      .catch((e) => {
        if (!stop) say(String(e));
      });
    return () => {
      stop = true;
    };
  }, [entry.id, entry.project, entry.revision]);
  return (
    <div className="ci-source">
      <div className="ci-bar">
        <strong>
          {entry.path} · L{entry.start}–{entry.end}
        </strong>
        <small>{entry.revision.slice(0, 12)}</small>
      </div>
      {error ? (
        <p role="alert">{error}</p>
      ) : (
        <pre tabIndex={0} aria-label="Local source excerpt">
          {data.split("\n").map((line, i) => (
            <span key={i} data-mark={entry.start + i === (mark || entry.start)}>
              <i>{entry.start + i}</i>
              {line}
              {"\n"}
            </span>
          ))}
        </pre>
      )}
      {data.length === 12000 && (
        <small>Excerpt truncated at 12,000 characters.</small>
      )}
    </div>
  );
}
export function SourceLinks({
  source: s,
  focus,
}: {
  source: SourceContext;
  focus: string;
}) {
  const [choice, pick] = useState(""),
    [stale, flag] = useState<string[]>([]),
    [verified, check] = useState(false);
  const ref = s.matches.find((x) => x.id === choice);
  useEffect(() => {
    if (!s.matches.length) return;
    let stop = false;
    function verify() {
      api<string[]>(code(s.matches[0].project) + "/verify", {
        items: s.matches,
      })
        .then((ids) => {
          if (!stop) {
            flag(ids);
            check(true);
          }
        })
        .catch(() => {
          if (!stop) check(false);
        });
    }
    verify();
    window.addEventListener("focus", verify);
    return () => {
      stop = true;
      window.removeEventListener("focus", verify);
    };
  }, [s]);
  return (
    <section className="ci-linked">
      <div className="ci-bar">
        <h4>Source evidence</h4>
        <small>
          {s.search_ms} ms · {s.matches.length} matches
        </small>
      </div>
      <p>{s.decision}</p>
      {s.disagreements.map((x) => (
        <p key={x} className="ci-warn">
          {x}
        </p>
      ))}
      {s.leads.map((h) => (
        <article key={h.cause}>
          <strong>Possible {h.cause} issue</strong>
          {stale.includes(h.citation.id) && (
            <p className="ci-warn">
              Historical lead · source changed. Investigate again before relying
              on this location.
            </p>
          )}
          <p>
            {h.explanation} {h.check}
          </p>
          <button onClick={() => pick(h.citation.id)}>
            {h.citation.evidence} · {h.citation.path} · L{h.citation.start}
          </button>
        </article>
      ))}
      {s.matches.length > 0 && (
        <small>
          Retrieval matches are leads for review. Source content stays outside
          the saved report.
        </small>
      )}
      {s.matches.map((c) => (
        <button
          key={c.id}
          className="ci-hit"
          data-focus={focus === c.evidence}
          aria-pressed={choice === c.id}
          onClick={() => pick(choice === c.id ? "" : c.id)}
        >
          <span>
            {c.evidence} · {c.symbol || "Module"} · {c.path} L{c.start}–{c.end}
            <small>
              {c.reasons.join(" · ")} · {c.revision.slice(0, 10)}
            </small>
          </span>
          <strong>
            {!verified
              ? "Unverified"
              : stale.includes(c.id)
                ? "Stale"
                : c.score}
          </strong>
        </button>
      ))}
      {ref && (
        <Excerpt entry={ref} key={ref.id + String(stale.includes(ref.id))} />
      )}
    </section>
  );
}

export default function Intelligence({
  projects,
  current,
}: {
  projects: { id: number; path: string }[];
  current: number | null | undefined;
}) {
  const [id, choose] = useState(current || projects[0]?.id || 0);
  const selected = projects.find((p) => p.id === id) ?? projects[0];
  return (
    <main className="pixel centre ci">
      <div className="px-head">
        <div>
          <small>LOCAL WORKSPACE / REPOSITORY</small>
          <h1>Code Intelligence</h1>
        </div>
        {selected && (
          <select
            aria-label="Indexed project"
            value={selected.id}
            onChange={(e) => choose(+e.target.value)}
          >
            {projects.map((p) => (
              <option value={p.id} key={p.id}>
                {p.path.split(/[\\/]/).pop()} · #{p.id}
              </option>
            ))}
          </select>
        )}
      </div>
      {selected ? (
        <Workspace
          key={selected.id}
          project={selected.id}
          path={selected.path}
        />
      ) : (
        <div className="empty">
          <CodeXml />
          <h2>Register a project first</h2>Use Projects to register a local
          folder. Indexing starts only when you request it.
        </div>
      )}
    </main>
  );
}

function Workspace({ project, path }: { project: number; path: string }) {
  const base = code(project);
  const [info, set] = useState<Status>(),
    [error, say] = useState(""),
    [pending, wait] = useState(false),
    [refresh, tick] = useState(0);
  const [query, type] = useState(""),
    [depth, setDepth] = useState(1),
    [method, change] = useState("hybrid"),
    [count, limit] = useState(8),
    [model, embed] = useState(""),
    [embeddingName, nameModel] = useState(""),
    [share, consent] = useState(false);
  const [results, show] = useState<Result>(),
    [active, select] = useState<Chunk>(),
    [offset, move] = useState(0),
    [mark, line] = useState(0);
  const request = useRef(0);
  const search = useCallback(
    async (q: string, focus = "", start = 0, semantic = false) => {
      const seq = ++request.current;
      wait(true);
      say("");
      try {
        const r = await api<Result>(
          semantic && share && model.startsWith("managed/")
            ? base.replace("/code/", "/models/embed/")
            : base + "/search",
          {
            query: q,
            top_k: count,
            depth,
            strategy: method,
            focus,
            offset: start,
            embedding: semantic && share ? model : "",
            share_embeddings: semantic && share,
          },
        );
        if (request.current !== seq) return;
        show(r);
        move(start);
        select(r.graph?.nodes.find((n) => n.id === focus) ?? r.hits[0]);
        line(Number(q.match(/:(\d+)\b/)?.[1] ?? 0));
      } catch (e) {
        if (seq === request.current) {
          say(String(e));
          show(undefined);
          select(undefined);
        }
      } finally {
        if (seq === request.current) {
          wait(false);
          consent(false);
        }
      }
    },
    [base, count, depth, method, model, share],
  );
  useEffect(() => {
    let stop = false,
      timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const status = await api<Status>(base + "/status");
        if (stop) return;
        set(status);
        if (status.progress.running) timer = setTimeout(poll, 450);
        else if (status.state?.at && !status.progress.error) {
          type("");
          search("");
        } else {
          show(undefined);
          select(undefined);
        }
      } catch (e) {
        if (!stop) say(String(e));
      }
    }
    poll();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [base, refresh]);
  async function update(action: string) {
    if (
      action === "delete" &&
      !window.confirm(
        "Delete this project's local code index? Saved investigations remain.",
      )
    )
      return;
    say("");
    wait(true);
    try {
      await api(base + "/index", { action });
      show(undefined);
      select(undefined);
      set(undefined);
      tick((n) => n + 1);
    } catch (e) {
      say(String(e));
    } finally {
      wait(false);
    }
  }
  const indexed = info?.state?.at;
  const busy = pending || !!info?.progress.running;
  const stats = info?.state;
  const graph = results?.graph;
  function jump(c: Chunk) {
    select(c);
    search(query, c.id, offset);
  }
  return (
    <>
      <section className="px-card">
        <div className="ci-bar">
          <div>
            <strong>{path}</strong>
            <small>
              Read-only · Python, JS, TS, JSX and TSX · no project commands
            </small>
          </div>
          <span className="ci-status">
            {info?.progress.running
              ? "Indexing…"
              : info?.progress.error
                ? "Index failed"
                : info?.stale || results?.stale
                  ? "Stale index"
                  : indexed
                    ? "Indexed"
                    : "No index"}
          </span>
        </div>
        {info?.progress.running && (
          <div role="status">
            Checking {info.progress.done ?? 0} / {info.progress.total ?? "…"}{" "}
            files{" "}
            <progress
              max={info.progress.total || 1}
              value={info.progress.done || 0}
            />
          </div>
        )}
        <div className="mc-line">
          <button
            disabled={busy}
            className="primary"
            onClick={() => update("update")}
          >
            <RefreshCw size={15} />
            {indexed ? "Update index" : "Index project"}
          </button>
          <button
            disabled={busy}
            onClick={() => {
              say("");
              tick((n) => n + 1);
            }}
          >
            Check status
          </button>
          {indexed && (
            <>
              <button disabled={busy} onClick={() => update("rebuild")}>
                Rebuild
              </button>
              <button disabled={busy} onClick={() => update("delete")}>
                Delete index
              </button>
            </>
          )}
        </div>
        {info?.progress.error && <p role="alert">{info.progress.error}</p>}
        {indexed && stats && (
          <>
            <div className="ci-numbers">
              {[
                [info.files, "Files"],
                [info.symbols, "Symbols"],
                [stats.parsed, "Parsed"],
                [stats.reused, "Reused"],
                [stats.ms + " ms", "Index time"],
              ].map(([n, label]) => (
                <div key={label}>
                  <strong>{n}</strong>
                  <small>{label}</small>
                </div>
              ))}
            </div>
            <div className="ci-bar">
              <div className="mc-line">
                {Object.entries(info.languages).map(([lang, n]) => (
                  <span className="ci-tag" key={lang}>
                    {lang} · {n}
                  </span>
                ))}
              </div>
              <small>
                {new Date(indexed).toLocaleString()} · {stats.removed} removed ·{" "}
                {stats.skipped} excluded · {stats.errors} parse errors
              </small>
            </div>
            {(info.stale || results?.stale) && (
              <p className="ci-warn">
                Files changed. Refresh the index to include their current
                versions.
              </p>
            )}
          </>
        )}
      </section>
      {error && <p role="alert">{error}</p>}
      {indexed && (
        <>
          <section className="px-card">
            <h2>
              <Search size={19} /> Code explorer
            </h2>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                search(query, "", 0, true);
              }}
            >
              <div className="px-line">
                <label>
                  Symbol, path, stack frame or symptom
                  <input
                    type="search"
                    value={query}
                    onChange={(e) => {
                      type(e.target.value);
                      consent(false);
                    }}
                    placeholder="Search the local index"
                    maxLength={1200}
                  />
                </label>
                <button disabled={busy} className="primary">
                  Search code
                </button>
              </div>
              <details>
                <summary>
                  Retrieval settings · {method} · top {count} · {depth} hops
                </summary>
                <div className="ac-grid">
                  <label>
                    Strategy
                    <select
                      value={method}
                      onChange={(e) => change(e.target.value)}
                    >
                      <option value="hybrid">Hybrid</option>
                      <option value="lexical">Lexical BM25</option>
                    </select>
                  </label>
                  <label>
                    Results
                    <input
                      type="number"
                      required
                      min={1}
                      max={12}
                      value={count}
                      onChange={(e) => limit(+e.target.value)}
                    />
                  </label>
                  <label>
                    Impact depth
                    <input
                      type="number"
                      required
                      min={0}
                      max={3}
                      value={depth}
                      onChange={(e) => setDepth(+e.target.value)}
                    />
                  </label>
                  {method === "hybrid" && (
                    <>
                      <label>
                        Local embedding model
                        <input
                          value={
                            model.startsWith("managed/") ? embeddingName : model
                          }
                          placeholder="Optional installed ID"
                          onChange={(e) => {
                            embed(e.target.value);
                            consent(false);
                          }}
                        />
                      </label>
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            const c = await selection("embeddings", true);
                            embed(c.handle);
                            nameModel(c.profile.model);
                            consent(false);
                            say("");
                          } catch (e) {
                            say(String(e));
                          }
                        }}
                      >
                        Use embedding profile
                      </button>
                    </>
                  )}
                </div>
                {method === "hybrid" && model && (
                  <label>
                    <input
                      type="checkbox"
                      checked={share}
                      onChange={(e) => consent(e.target.checked)}
                    />
                    Send this query and up to 12 short excerpts to the installed
                    Ollama embedding model for this search.
                  </label>
                )}
              </details>
            </form>
            {results && (
              <>
                <small role="status">
                  {results.hits.length} results · {results.total} indexed chunks
                  · embeddings {results.semantic}
                </small>
                <div className="ci-split">
                  <div className="ci-results">
                    {results.hits.map((h, i) => (
                      <button
                        key={h.id}
                        className="ci-hit"
                        aria-pressed={active?.id === h.id}
                        onClick={() => jump(h)}
                      >
                        <span>
                          {offset + i + 1} · {h.symbol || "Module"}
                          <small>
                            {h.path} · L{h.start}–{h.end}
                          </small>
                          <small>{h.reasons?.join(" · ")}</small>
                        </span>
                        <strong>{h.score}</strong>
                      </button>
                    ))}
                    {!query && (
                      <div className="mc-line">
                        <button
                          disabled={!offset || busy}
                          onClick={() =>
                            search("", "", Math.max(0, offset - count))
                          }
                        >
                          Previous
                        </button>
                        <button
                          disabled={offset + count >= results.total || busy}
                          onClick={() => search("", "", offset + count)}
                        >
                          Next
                        </button>
                      </div>
                    )}
                  </div>
                  {active && (
                    <div>
                      <h4>
                        <FileCode2 size={16} />{" "}
                        {active.parent && active.parent + "."}
                        {active.symbol || "Module section"}
                      </h4>
                      <small>
                        {active.kind} · {active.language}{" "}
                        {active.exported ? " · exported" : ""}{" "}
                        {active.routes.join(" · ")}{" "}
                        {info.changes[active.path]?.includes(active.id)
                          ? " · working tree change"
                          : ""}
                      </small>
                      <Excerpt
                        key={active.id + active.revision + refresh}
                        entry={reference(active, project)}
                        mark={mark}
                      />
                      <small>
                        Imports · {active.imports.join(", ") || "None recorded"}
                      </small>
                      {info.git && (
                        <small>
                          Recent file history ·{" "}
                          {info.history
                            .filter((c) => c.paths.includes(active.path))
                            .map((c) => c.commit)
                            .join(", ") || "No matching commit in this window"}
                        </small>
                      )}
                    </div>
                  )}
                </div>
              </>
            )}
          </section>
          {active && graph && (
            <section className="px-card">
              <h2>
                <GitBranch size={19} /> Dependency graph
              </h2>
              <p>
                {graph.nodes.length - 1} neighbouring chunks ·{" "}
                {new Set(graph.nodes.map((n) => n.path)).size} files in view
              </p>
              <small>
                Solid edges indicate resolved syntax. Dashed edges indicate
                inferred references. Select a node to explore its neighbours.
              </small>
              <div className="ci-graph">
                {graph.edges.map((e) => {
                  const a = graph.nodes.find((n) => n.id === e.from)!,
                    b = graph.nodes.find((n) => n.id === e.to)!;
                  return (
                    <div
                      className="ci-arc"
                      key={e.from + e.kind + e.to}
                      data-verified={e.verified}
                    >
                      {[a, b].map((n, i) => (
                        <div key={n.id}>
                          {i === 1 && (
                            <span>
                              {e.kind} <ArrowRight size={14} />
                            </span>
                          )}
                          <button
                            onClick={() => jump(n)}
                            aria-pressed={active.id === n.id}
                          >
                            {e.kind === "import" ||
                            (e.kind === "export" && i === 0)
                              ? "Module"
                              : n.symbol || "Module"}
                            <small>{n.path}</small>
                          </button>
                        </div>
                      ))}
                    </div>
                  );
                })}
              </div>
              {!graph.edges.length && (
                <small>No resolved neighbours within this depth.</small>
              )}
            </section>
          )}
          <section className="px-card">
            <h2>Git activity</h2>
            <small>
              Snapshot at index time. Changes are review leads only.
            </small>
            {!info.git ? (
              <p>Local history unavailable</p>
            ) : (
              <>
                <h4>Working tree compared with HEAD</h4>
                <div className="mc-line">
                  {Object.keys(info.changes).map((p) => (
                    <button
                      key={p}
                      onClick={() => {
                        type(p);
                        search(p);
                      }}
                    >
                      {p} · {info.changes[p].length} changed chunks{" "}
                      {info.changed_symbols[p]?.join(", ")}
                    </button>
                  ))}
                </div>
                {info.history.map((c) => (
                  <article className="ci-commit" key={c.commit}>
                    <strong>
                      {c.commit} ·{" "}
                      {new Date(c.time * 1000).toLocaleDateString()}
                    </strong>
                    <div className="mc-line">
                      {c.paths.map((p) => (
                        <button
                          key={p}
                          onClick={() => {
                            type(p);
                            search(p);
                          }}
                        >
                          {p}
                        </button>
                      ))}
                    </div>
                  </article>
                ))}
              </>
            )}
          </section>
        </>
      )}
    </>
  );
}
