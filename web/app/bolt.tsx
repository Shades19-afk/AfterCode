"use client";
import { useState, useEffect } from "react";
import { Play, Gauge } from "lucide-react";
import { request, type Definition, type Project } from "./scout-types";
import Results, { type Report, labels, unit } from "./bolt-results";
import "./pixel.css";
import "./bolt.css";

type History = { history: Report[]; active: string[] };
async function api<T>(path = "", data?: unknown): Promise<T> {
  const res = await fetch(
    "/api/bolt" + path,
    data
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Aftercode": "local",
          },
          body: JSON.stringify(data),
        }
      : { cache: "no-store" },
  );
  if (!res.ok)
    throw Error((await res.json()).detail || "Performance service unavailable");
  return res.json();
}

const keys = [
  "load",
  "dom",
  "ttfb",
  "fcp",
  "lcp",
  "cls",
  "transfer",
  "javascript",
  "api",
  "interaction",
];
function Budgets({
  url,
  project,
  dirty,
}: {
  url: string;
  project: number | null;
  dirty: (value: boolean) => void;
}) {
  const [limits, set] = useState<Record<string, number>>(),
    [error, say] = useState(""),
    [saved, done] = useState(false),
    [saving, lock] = useState(false);
  useEffect(() => {
    let stopped = false;
    const timer = setTimeout(() => {
      if (url)
        api<Record<string, number>>("/limits", { url, project_id: project })
          .then((v) => {
            if (!stopped) set(v);
          })
          .catch((e) => {
            if (!stopped) say(String(e));
          });
    }, 300);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [url, project]);
  return (
    <details className="bl-limits">
      <summary>
        <Gauge size={17} />
        Performance budgets{" "}
        {limits && " · " + Object.keys(limits).length + " set"}
      </summary>
      <p>
        Median limits for{" "}
        {project ? "the selected project" : "this exact target"}. Blank removes
        a limit. Missing observations stay unverified.
      </p>
      {limits ? (
        <fieldset disabled={saving}>
          <div className="bl-fields">
            {keys.map((k) => (
              <label key={k}>
                {labels[k]} {unit(k)}
                <input
                  type="number"
                  min={0}
                  max={1e10}
                  step="any"
                  placeholder="No limit"
                  value={limits[k] ?? ""}
                  onChange={(e) => {
                    let v = { ...limits };
                    if (!e.target.value) delete v[k];
                    else v[k] = Number(e.target.value);
                    set(v);
                    done(false);
                    dirty(true);
                  }}
                />
              </label>
            ))}
          </div>
          <button
            type="button"
            onClick={async () => {
              lock(true);
              try {
                await api("/limits?save=true", {
                  url,
                  project_id: project,
                  limits,
                });
                dirty(false);
                done(true);
                say("");
              } catch (e) {
                say(String(e));
              } finally {
                lock(false);
              }
            }}
          >
            Save budgets
          </button>
          {saved && <p role="status">Limits saved locally</p>}
        </fieldset>
      ) : (
        !error && <p>Enter a loopback URL to load budgets.</p>
      )}
      {error && <p role="alert">{error}</p>}
    </details>
  );
}

export default function Bolt({ current }: { current: number }) {
  const [library, list] = useState<Definition[]>([]),
    [projects, setProjects] = useState<Project[]>([]),
    [history, remember] = useState<Report[]>([]),
    [report, show] = useState<Report>(),
    [key, watch] = useState(""),
    [busy, lock] = useState(""),
    [error, say] = useState(""),
    [chosen, choose] = useState(""),
    [url, target] = useState(""),
    [project, assign] = useState(current ? String(current) : ""),
    [devices, select] = useState("desktop"),
    [warm, cache] = useState(false),
    [samples, count] = useState(1),
    [cycles, loop] = useState(1),
    [approved, approve] = useState(false),
    [repeat, allow] = useState(false),
    [edited, dirty] = useState(false);
  const flow = library.find((d) => String(d.id) === chosen)?.scenario,
    address = flow?.url || url;
  const total = samples * (devices === "both" ? 2 : 1) * (warm ? 2 : 1),
    repeated =
      total > 1 ||
      cycles > 1 ||
      flow?.steps.some(
        (s, i, steps) =>
          s.action === "double" ||
          (!s.action.startsWith("assert") &&
            s.action !== "wait" &&
            steps
              .slice(0, i)
              .some((a) => JSON.stringify(a) === JSON.stringify(s))),
      );
  useEffect(() => {
    request<Definition[]>("/library")
      .then(list)
      .catch((e) => say(String(e)));
    fetch("/api/projects")
      .then((r) => r.json())
      .then(setProjects)
      .catch((e) => say(String(e)));
    api<History>()
      .then((h) => {
        remember(h.history);
        watch(h.active.at(-1) ?? h.history[0]?.id ?? "");
      })
      .catch((e) => say(String(e)));
  }, []);
  useEffect(() => {
    if (!key) return;
    let stopped = false,
      timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const r = await api<Report>("/" + key);
        if (stopped) return;
        if (r.status === "Running") {
          lock("Attempted " + r.completed + " / " + r.total);
          timer = setTimeout(poll, 650);
          return;
        }
        show(r);
        remember((await api<History>()).history);
      } catch (e) {
        if (!stopped) say(String(e));
      }
      if (!stopped) {
        lock("");
        watch("");
      }
    }
    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [key]);
  return (
    <main className="pixel bolt">
      <div className="px-head">
        <div>
          <h4>BOLT &nbsp; / &nbsp; LOCAL BROWSER LAB</h4>
          <h1>Performance</h1>
        </div>
        <select
          aria-label="Measurement history"
          value={report?.id ?? ""}
          disabled={!!busy}
          onChange={(e) => {
            watch(e.target.value);
            say("");
          }}
        >
          <option value="" disabled>
            Measurement history
          </option>
          {history.map((r) => (
            <option key={r.id} value={r.id}>
              {new Date(r.started).toLocaleString()} · {r.target} · {r.status}
            </option>
          ))}
        </select>
      </div>
      <form
        className="px-card"
        onChange={(e) => {
          if (!(e.target as HTMLElement).closest(".bl-consent")) {
            approve(false);
            allow(false);
          }
        }}
        onSubmit={async (e) => {
          e.preventDefault();
          say("");
          lock("Queueing lab");
          const f = new FormData(e.currentTarget);
          try {
            const created = await api<{ id: string }>("", {
              url: address,
              project_id: Number(project) || null,
              devices: devices === "both" ? ["desktop", "mobile"] : [devices],
              warm,
              samples,
              cycles,
              cpu: Number(f.get("cpu")),
              latency_ms: Number(f.get("delay")),
              approved,
              repeat,
              scenario: flow ?? null,
            });
            show(undefined);
            watch(created.id);
            approve(false);
            allow(false);
          } catch (e) {
            lock("");
            say(String(e));
          }
        }}
      >
        <fieldset disabled={!!busy}>
          <div className="px-line">
            <label>
              SCOUT workflow
              <select
                value={chosen}
                onChange={(e) => {
                  choose(e.target.value);
                  loop(1);
                  assign(
                    String(
                      library.find((d) => String(d.id) === e.target.value)
                        ?.project_id ?? "",
                    ),
                  );
                  dirty(false);
                }}
              >
                <option value="">Read-only navigation</option>
                {library.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.scenario.name}
                  </option>
                ))}
              </select>
            </label>
            <label style={{ flexGrow: 2 }}>
              Local target
              <input
                required
                type="url"
                readOnly={!!flow}
                placeholder="http://127.0.0.1:4177/fixed/"
                value={address}
                onChange={(e) => {
                  target(e.target.value);
                  dirty(false);
                }}
              />
            </label>
            <label>
              Budget scope
              <select
                value={project}
                onChange={(e) => {
                  assign(e.target.value);
                  dirty(false);
                }}
              >
                <option value="">Target URL</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.path}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="bl-fields">
            <label>
              Profile
              <select value={devices} onChange={(e) => select(e.target.value)}>
                <option value="desktop">Desktop</option>
                <option value="mobile">Mobile</option>
                <option value="both">Both devices</option>
              </select>
            </label>
            <label>
              Cache
              <select
                value={warm ? "both" : "cold"}
                onChange={(e) => cache(e.target.value === "both")}
              >
                <option value="cold">Cold</option>
                <option value="both">Cold + simulated warm</option>
              </select>
            </label>
            <label>
              Samples
              <input
                type="number"
                required
                min={1}
                max={7}
                value={samples || ""}
                onChange={(e) => count(Number(e.target.value))}
              />
            </label>
            <label>
              Added delay (ms)
              <input
                name="delay"
                defaultValue="0"
                type="number"
                min={0}
                max={500}
                required
              />
            </label>
            <label>
              CPU slowdown
              <select name="cpu">
                {[1, 2, 3, 4, 5, 6].map((n) => (
                  <option value={n} key={n}>
                    {n}×
                  </option>
                ))}
              </select>
            </label>
            {flow && (
              <label>
                Cycles per sample
                <input
                  type="number"
                  required
                  min={1}
                  max={5}
                  value={cycles || ""}
                  onChange={(e) => loop(Number(e.target.value))}
                />
              </label>
            )}
          </div>
          <Budgets
            key={JSON.stringify([address, project])}
            project={Number(project) || null}
            url={address}
            dirty={dirty}
          />
          {flow && (
            <div className="px-review">
              <strong>Review each action on the disposable target</strong>
              <ol>
                {flow.steps.map((s, i) => (
                  <li key={i}>
                    {s.action} · {s.by} {s.role} {s.target} {s.value}
                  </li>
                ))}
              </ol>
            </div>
          )}
          <div className="bl-consent">
            {flow && (
              <label>
                <input
                  type="checkbox"
                  checked={approved}
                  onChange={(e) => approve(e.target.checked)}
                />
                I approve these steps and possible writes on this disposable
                app.
              </label>
            )}
            {repeated && (
              <label>
                <input
                  type="checkbox"
                  checked={repeat}
                  onChange={(e) => allow(e.target.checked)}
                />
                I approve repeated loads and any repeated actions, including
                double clicks.
              </label>
            )}
          </div>
          <div className="px-head bl-run">
            <p>
              {total} of 12 allowed loads ·{" "}
              {total * cycles * (flow?.steps.length ?? 0)} of 120 steps · 90 s
              maximum
              <br />
              Lab observations only. Use three or more samples to classify
              changes.
            </p>
            <button
              className="primary"
              disabled={
                edited ||
                total > 12 ||
                !!(flow && !approved) ||
                !!(repeated && !repeat)
              }
            >
              <Play size={16} />
              {busy || "Measure performance"}
            </button>
          </div>
          {edited && <p role="status">Save edited budgets before measuring.</p>}
        </fieldset>
      </form>
      {error && <p role="alert">{error}</p>}
      {report && (
        <Results
          key={report.id}
          report={report}
          compare={(id) => watch(report.id + "?before=" + id)}
        />
      )}
    </main>
  );
}
