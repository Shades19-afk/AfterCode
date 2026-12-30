"use client";
import { useState, useEffect, lazy, Suspense } from "react";
import { Shell, Help, readRoute, navigate } from "./shell";
import Overview, { Environment } from "./overview";
import {
  Folder,
  Play,
  CheckCircle,
  TriangleAlert,
  ArrowDownToLine,
  ScanLine,
  ChevronRight,
  Activity,
} from "lucide-react";
const History = lazy(() => import("./history"));
const Pipelines = lazy(() => import("./pipelines"));
const Scout = lazy(() => import("./scout"));
const Tesla = lazy(() => import("./tesla"));
const Nexus = lazy(() => import("./nexus"));
const Pixel = lazy(() => import("./pixel"));
const Bolt = lazy(() => import("./bolt"));
import AuditCentre from "./audit";
const Intelligence = lazy(() => import("./intelligence"));
const Forge = lazy(() => import("./forge"));
const ModelSettings = lazy(() => import("./model-settings"));
const Sample = lazy(() => import("./sample"));
type Finding = {
  at: string;
  agent: string;
  check: string;
  detail: string;
  location: string;
  action: string;
  status: "pass" | "warn" | "skip" | "error";
};
export type Project = {
  path: string;
  framework: string;
  manager: string;
  id: number;
  events: Finding[];
};
const label = (path: string) => path.split(/[\\/]/).pop();
async function request(route: string, data?: object) {
  const res = await fetch(
    "/api/projects" + route,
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
  if (!res.ok) throw Error((await res.json()).detail || "Request failed");
  return res;
}
export default function Home() {
  const [{ tab, run: report }, route] = useState({ tab: "overview", run: "" });
  const [ready, loaded] = useState(false);
  useEffect(() => {
    const sync = () => {
      if (location.hash.startsWith("#/") || !location.hash) route(readRoute());
    };
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);
  function choose(key: number) {
    select(key);
    localStorage.setItem("ac.project", String(key));
    filter(false);
    setError("");
  }
  const [projects, setProjects] = useState<Project[]>([]),
    [id, select] = useState(0),
    [path, setPath] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [only, filter] = useState(false),
    [stream, setStream] = useState<Finding[]>([]);
  async function refresh(key?: number) {
    const items: Project[] = await (await request("")).json();
    setProjects(items);
    const saved = Number(localStorage.getItem("ac.project"));
    choose(key ?? items.find((x) => x.id === saved)?.id ?? items[0]?.id ?? 0);
  }
  useEffect(() => {
    refresh()
      .catch((e) => setError(String(e)))
      .finally(() => loaded(true));
  }, []);
  const p = projects.find((item) => item.id === id),
    events = busy ? stream : (p?.events ?? []),
    issues = events.filter((e) => ["warn", "error"].includes(e.status));
  async function run(folder?: string) {
    setBusy(true);
    setStream([]);
    filter(false);
    setError("");
    try {
      let key = id;
      if (folder) {
        key = (await (await request("", { path: folder })).json()).id;
        await refresh(key);
        setPath("");
      }
      const reader = (await request("/" + key + "/scan", {}))
        .body!.pipeThrough(new TextDecoderStream())
        .getReader();
      let pending = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        const parts = (pending + value).split("\n");
        pending = parts.pop()!;
        const rows = parts.map((s) => JSON.parse(s));
        setStream((prev) => [...prev, ...rows]);
      }
      await refresh(key);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Shell tab={tab} projects={projects} selected={id} select={choose}>
      {error && (
        <div role="alert" className="service-error">
          {error}
          <button onClick={() => refresh().catch((e) => setError(String(e)))}>
            Refresh projects
          </button>
        </div>
      )}
      {!ready ? (
        <p role="status">Loading workspace…</p>
      ) : (
        <Suspense fallback={<p role="status">Loading workspace…</p>}>
          {(tab === "overview" || tab === "reports") && (
            <Overview key={tab + id} project={p} reports={tab === "reports"} />
          )}
          {tab === "sample" && <Sample />}
          {tab === "environment" && <Environment />}
          {(tab === "preferences" || tab === "help") && <Help tab={tab} />}
          {tab === "pipelines" && <Pipelines />}
          {tab === "auto" && <Tesla />}
          {tab === "nexus" && <Nexus />}
          {tab === "pixel" && <Pixel />}
          {tab === "bolt" && <Bolt current={id} />}
          {tab === "code" && <Intelligence projects={projects} current={id} />}
          {tab === "forge" && <Forge projects={projects} current={id} />}
          {tab === "ai" && <ModelSettings />}
          {tab === "audit" && (
            <AuditCentre
              key={report + ":" + id}
              projects={projects}
              current={id}
              run={report}
            />
          )}
          {(tab === "live" || tab === "library") && (
            <Scout
              projects={projects}
              current={id}
              library={tab === "library"}
              live={() => navigate("live")}
            />
          )}
          {tab === "projects" && (
            <main className="inspector">
              <aside>
                <h4>PROJECTS</h4>
                {projects.map((item) => (
                  <button
                    key={item.id}
                    disabled={busy}
                    title={item.path}
                    className={id === item.id ? "active" : ""}
                    onClick={() => {
                      choose(item.id);
                      filter(false);
                      setError("");
                    }}
                  >
                    <Folder size={16} />
                    {label(item.path)}
                  </button>
                ))}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    run(path);
                  }}
                >
                  <label htmlFor="path">Local project folder</label>
                  <input
                    id="path"
                    placeholder="C:\dev\my-app"
                    required
                    value={path}
                    onChange={(e) => setPath(e.target.value)}
                  />
                  <button disabled={busy || !path.trim()}>
                    Add & inspect <ChevronRight size={15} />
                  </button>
                </form>
                <button disabled={busy} onClick={() => run("examples/tiny")}>
                  Inspect sample
                </button>
              </aside>
              <article>
                <section>
                  <h1>{p ? label(p.path) : "Project inspector"}</h1>
                  {p && (
                    <button
                      className="primary"
                      disabled={busy}
                      onClick={() => run()}
                    >
                      <Play size={15} />
                      {busy ? "Inspecting…" : "Run again"}
                    </button>
                  )}
                </section>
                <p>
                  {p
                    ? p.path + " · " + p.framework + " · " + p.manager
                    : "Add a local folder or try the included sample."}
                </p>

                {p && (
                  <div className="stats">
                    {[
                      ["Checks", events.length, <Activity key="a" />],
                      [
                        "Passed",
                        events.filter((e) => e.status === "pass").length,
                        <CheckCircle key="b" />,
                      ],
                      ["Review", issues.length, <TriangleAlert key="c" />],
                    ].map(([name, n, icon]) => (
                      <div key={String(name)}>
                        {icon}
                        {name}
                        <strong>{n}</strong>
                      </div>
                    ))}
                  </div>
                )}
                {p && !busy && <History key={p.id} project={p.id} />}
                {events.length ? (
                  <>
                    <section>
                      <h2>Inspection log</h2>
                      <button onClick={() => filter(!only)}>
                        {only ? "Show all" : "Issues only"}
                      </button>
                      <a
                        download="aftercode.json"
                        href={
                          "data:application/json;charset=utf-8," +
                          encodeURIComponent(JSON.stringify(events, null, 2))
                        }
                      >
                        <ArrowDownToLine size={16} /> JSON
                      </a>
                    </section>
                    <div className="log">
                      {(only ? issues : events).map((e, i) => (
                        <details open={!!e.action} key={id + e.at + i}>
                          <summary>
                            <b className={e.status}>{e.status}</b>
                            <span>
                              {e.check}
                              <code>{e.location}</code>
                            </span>
                            <small>{e.agent}</small>
                          </summary>
                          <p>{e.detail}</p>
                          {e.action && <p>{e.action}</p>}
                        </details>
                      ))}
                      {only && !issues.length && <p>No issues flagged.</p>}
                    </div>
                    <p>
                      Latest inspection ·{" "}
                      {new Date(events[0].at).toLocaleString()}
                    </p>
                  </>
                ) : (
                  <div className="empty">
                    <ScanLine size={52} />
                    <h2>
                      {busy ? "Inspecting…" : "Ready for your first scan"}
                    </h2>
                    Review project setup, scripts and unfinished work.
                  </div>
                )}
                <footer>
                  Read-only inspection · No project scripts executed · No AI key
                  needed
                </footer>
              </article>
            </main>
          )}
        </Suspense>
      )}
    </Shell>
  );
}
