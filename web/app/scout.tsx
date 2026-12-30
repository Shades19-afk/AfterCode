"use client";
import { useEffect, useState, useRef } from "react";
import { Play, Pause, Square, MonitorPlay, RotateCcw } from "lucide-react";
import {
  type Run,
  type Summary,
  type Project,
  type Config,
  type Definition,
  initial,
  base,
  request,
  time,
} from "./scout-types";
import Editor from "./scenario-editor";
import Results from "./scout-report";
import "./scout.css";

export default function Scout({
  projects,
  current,
  library,
  live,
}: {
  projects: Project[];
  current: number;
  library: boolean;
  live: () => void;
}) {
  const [items, setItems] = useState<Definition[]>([]),
    [selected, select] = useState(""),
    [cfg, configure] = useState<Config>({
      ...initial,
      project_id: current || null,
    }),
    [run, show] = useState<Run>(),
    [history, setHistory] = useState<Summary[]>([]),
    [busy, setBusy] = useState(false),
    [error, fail] = useState(""),
    [loading, load] = useState(true),
    [running, queue] = useState<string[]>([]),
    [note, notify] = useState("");
  const abort = useRef<AbortController | null>(null);
  async function libraryItems() {
    setItems(await request<Definition[]>("/library"));
  }
  async function refresh() {
    const data = await request<{ running: string[]; history: Summary[] }>(
      "/runs",
    );
    setHistory(data.history);
    queue(data.running);
  }
  useEffect(() => {
    Promise.all([refresh(), libraryItems()])
      .catch((e) => fail(String(e)))
      .finally(() => load(false));
    return () => abort.current?.abort();
  }, []);
  const update = (c: Partial<Config>) => configure({ ...cfg, ...c });
  function useDefinition(d?: Definition) {
    select(d ? String(d.id ?? "draft") : "");
    update({
      scenario: d?.scenario ?? null,
      project_id: d?.project_id ?? null,
      url: d?.scenario.url ?? cfg.url,
      viewport: d
        ? d.scenario.steps.some((s) => s.action === "tap")
          ? "mobile"
          : "desktop"
        : "both",
    });
    show(undefined);
    fail("");
  }
  async function watch(key?: string, config = cfg) {
    if (
      !key &&
      config.scenario &&
      !confirm(
        "Run " +
          config.scenario.name +
          " on " +
          config.url +
          "? Interactions can change data. Use authorized disposable test data only.",
      )
    )
      return;
    setBusy(true);
    fail("");
    notify("");
    show(undefined);
    const ctl = new AbortController();
    abort.current = ctl;
    try {
      if (!key) {
        const payload = {
          ...config,
          scenario: config.scenario
            ? { ...config.scenario, url: config.url }
            : null,
        };
        key = (await request<{ id: string }>("/runs", payload)).id;
      }
      const response = await fetch(base + "/runs/" + key + "/stream", {
        cache: "no-store",
        signal: ctl.signal,
      });
      if (!response.ok) throw Error("Run unavailable. Refresh history.");
      const reader = response
        .body!.pipeThrough(new TextDecoderStream())
        .getReader();
      let pending = "";
      while (true) {
        const chunk = await reader.read();
        if (chunk.done) break;
        const rows = (pending + chunk.value).split("\n");
        pending = rows.pop()!;
        for (const row of rows) {
          const snapshot: Run = JSON.parse(row);
          show(snapshot);
          if (snapshot.status === "paused") notify("");
        }
      }
    } catch (e) {
      if (!ctl.signal.aborted) fail(String(e));
    } finally {
      if (!ctl.signal.aborted) {
        setBusy(false);
        notify("");
        refresh().catch((e) => fail(String(e)));
      }
    }
  }
  async function control(cmd: string) {
    try {
      const result = await request<Run>("/runs/" + run!.id + "/" + cmd, {});
      if (cmd === "remove") show(result);
      else
        notify(
          cmd === "pause"
            ? "Pause requested at next step"
            : cmd === "stop"
              ? "Stopping…"
              : "",
        );
    } catch (e) {
      fail(String(e));
    }
  }
  if (library)
    return (
      <>
        {error && <p role="alert">{error}</p>}
        <Editor
          projects={projects}
          items={items}
          refresh={libraryItems}
          run={(d) => {
            if (!busy) {
              useDefinition({ ...d, id: undefined });
              live();
            } else {
              live();
              fail("Stop the active test before switching scenarios.");
            }
          }}
        />
      </>
    );
  return (
    <main className="scout">
      <aside>
        <h4>TEST SETUP</h4>
        <fieldset disabled={busy} className="setup">
          <label>
            Scenario
            <select
              value={selected}
              onChange={(e) =>
                useDefinition(
                  items.find((i) => String(i.id) === e.target.value),
                )
              }
            >
              <option value="">Read-only baseline</option>
              {selected === "draft" && (
                <option value="draft">{cfg.scenario?.name} · draft</option>
              )}
              {items.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.scenario.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Application URL
            <input
              type="url"
              placeholder="http://localhost:3000"
              value={cfg.url}
              onChange={(e) => update({ url: e.target.value })}
            />
          </label>
          <label>
            Viewport
            <select
              value={cfg.viewport}
              onChange={(e) => update({ viewport: e.target.value })}
            >
              <option value="both">Desktop + mobile</option>
              <option value="desktop">Desktop · 1366</option>
              <option value="tablet">Tablet · 820</option>
              <option value="mobile">Mobile · 390</option>
            </select>
          </label>
          <details>
            <summary>Execution options</summary>
            <label>
              Timeout per action (ms)
              <input
                type="number"
                min="200"
                max="30000"
                value={cfg.timeout_ms}
                onChange={(e) => update({ timeout_ms: Number(e.target.value) })}
              />
            </label>
            <label>
              Total budget (seconds)
              <input
                type="number"
                min="3"
                max="300"
                value={cfg.budget_s}
                onChange={(e) => update({ budget_s: Number(e.target.value) })}
              />
            </label>
            {(["headed", "trace", "video"] as const).map((flag, i) => (
              <label className="toggle" key={flag}>
                <input
                  type="checkbox"
                  checked={cfg[flag]}
                  onChange={(e) => update({ [flag]: e.target.checked })}
                />
                {["Visible browser", "Action trace", "Record video"][i]}
              </label>
            ))}
          </details>
        </fieldset>
        <p>
          Authorized apps only. Use synthetic data. Screenshots and video can
          include visible content.
        </p>
        <h4>EXECUTIONS</h4>
        {loading && <p>Loading history…</p>}
        {running.map((id) => (
          <button key={id} disabled={busy} onClick={() => watch(id)}>
            Watch · {id.slice(0, 8)}
          </button>
        ))}
        <div className="archive">
          {history.map((h) => (
            <button
              disabled={busy}
              key={h.id}
              aria-pressed={run?.id === h.id}
              onClick={() => watch(h.id)}
            >
              <small className={h.status}>
                {h.status} · {time(h.duration_ms)}
              </small>
              {h.name}
              <time>{new Date(h.started_at).toLocaleString()}</time>
            </button>
          ))}
          {!loading && !history.length && (
            <p>Completed tests will appear here.</p>
          )}
        </div>
      </aside>
      <article>
        <h4>WORKSPACE　/　SCOUT</h4>
        <section>
          <h1>Live Testing</h1>
          {busy ? (
            <>
              <button
                disabled={!run || !!note}
                onClick={() =>
                  control(run?.status === "paused" ? "resume" : "pause")
                }
              >
                <Pause size={14} />
                {run?.status === "paused" ? "Resume" : "Pause"}
              </button>
              <button disabled={!run} onClick={() => control("stop")}>
                <Square size={14} />
                Stop
              </button>
            </>
          ) : (
            <>
              {run && (
                <button
                  onClick={() => {
                    configure(run.config);
                    select(run.config.scenario ? "draft" : "");
                    watch(undefined, run.config);
                  }}
                >
                  <RotateCcw size={14} />
                  {run.status === "failed" ? "Rerun failed test" : "Rerun"}
                </button>
              )}
              <button
                className="primary"
                disabled={!cfg.url.trim()}
                onClick={() => watch()}
              >
                <Play size={15} />
                Start test
              </button>
            </>
          )}
        </section>
        {error && <p role="alert">{error}</p>}
        {note && <p role="status">{note}</p>}
        {run ? (
          <Results
            key={run.id}
            r={run}
            history={history}
            onRemove={() => control("remove")}
            busy={busy}
          />
        ) : (
          <>
            <div className="screen">
              <section>
                <i />
                <small>Chromium · {cfg.viewport}</small>
              </section>
              <div className="standby">
                <MonitorPlay size={44} />
                <h2>{busy ? "Connecting to SCOUT…" : "Browser preview"}</h2>
                <p>
                  {cfg.scenario
                    ? "Review the actions below before starting."
                    : "Enter a local URL to inspect page load, resources, layout and accessibility signals."}
                </p>
              </div>
            </div>
            {cfg.scenario && (
              <>
                <h2>{cfg.scenario.name}</h2>
                {cfg.scenario.steps.map((s, i) => (
                  <p key={i}>
                    {i + 1} · {s.action}　{s.target}　{s.value}
                  </p>
                ))}
              </>
            )}
          </>
        )}
      </article>
    </main>
  );
}
