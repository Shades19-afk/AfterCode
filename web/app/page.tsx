"use client";
import { useState, useEffect } from "react";
import History from "./history";
import Pipelines from "./pipelines";
import Scout from "./scout";
import Tesla from "./tesla";
import Nexus from "./nexus";
import Pixel from "./pixel";
import Bolt from "./bolt";
import AuditCentre from "./audit";
import Intelligence from "./intelligence";
import Forge from "./forge";
import ModelSettings from "./model-settings";
import { Settings2 } from "lucide-react";
import { ScanEye } from "lucide-react";
import {
  CodeXml,
  ClipboardCheck,
  Zap,
  Layers,
  Folder,
  Play,
  CheckCircle,
  TriangleAlert,
  ArrowDownToLine,
  ScanLine,
  ChevronRight,
  Activity,
  Workflow,
  MonitorPlay,
  Waypoints,
  Library,
  GitPullRequest,
} from "lucide-react";
type Finding = {
  at: string;
  agent: string;
  check: string;
  detail: string;
  location: string;
  action: string;
  status: "pass" | "warn" | "skip" | "error";
};
type Project = {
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
  const [tab, setTab] = useState("projects");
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
    select(key ?? items[0]?.id ?? 0);
  }
  useEffect(() => {
    refresh().catch((e) => setError(String(e)));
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
    <>
      <header>
        <div>
          <Layers color="#b7a2ff" />
          AfterCode
        </div>
        <nav aria-label="Workspace">
          <button
            aria-pressed={tab === "projects"}
            onClick={() => setTab("projects")}
          >
            <Folder size={15} />
            Projects
          </button>
          <button
            aria-pressed={tab === "audit"}
            onClick={() => setTab("audit")}
          >
            <ClipboardCheck size={16} />
            Audit Centre
          </button>
          <button aria-pressed={tab === "ai"} onClick={() => setTab("ai")}>
            <Settings2 size={16} />
            AI Settings
          </button>
          <button aria-pressed={tab === "code"} onClick={() => setTab("code")}>
            <CodeXml size={16} />
            Code Intelligence
          </button>
          <button
            aria-pressed={tab === "forge"}
            onClick={() => setTab("forge")}
          >
            <GitPullRequest size={16} />
            Repair Proposals
          </button>
          <button aria-pressed={tab === "auto"} onClick={() => setTab("auto")}>
            <Waypoints size={16} />
            Auto Test
          </button>
          <button aria-pressed={tab === "live"} onClick={() => setTab("live")}>
            <MonitorPlay size={16} />
            Live Testing
          </button>
          <button
            aria-pressed={tab === "library"}
            onClick={() => setTab("library")}
          >
            <Library size={16} />
            Test Library
          </button>
          <button
            aria-pressed={tab === "pipelines"}
            onClick={() => setTab("pipelines")}
          >
            <Workflow size={16} />
            Pipelines
          </button>
          <button
            aria-pressed={tab === "nexus"}
            onClick={() => setTab("nexus")}
          >
            <CheckCircle size={16} />
            Nexus
          </button>
          <button
            aria-pressed={tab === "pixel"}
            onClick={() => setTab("pixel")}
          >
            <ScanEye size={16} />
            Visual Testing
          </button>
          <button aria-pressed={tab === "bolt"} onClick={() => setTab("bolt")}>
            <Zap size={16} />
            Performance
          </button>
        </nav>
        <small>● &nbsp; LOCAL WORKSPACE</small>
      </header>
      {tab === "pipelines" && <Pipelines />}
      {tab === "auto" && <Tesla />}
      {tab === "nexus" && <Nexus />}
      {tab === "pixel" && <Pixel />}
      {tab === "bolt" && <Bolt />}
      {tab === "code" && <Intelligence projects={projects} current={id} />}
      {tab === "forge" && <Forge projects={projects} current={id} />}
      {tab === "ai" && <ModelSettings />}
      {tab === "audit" && <AuditCentre projects={projects} />}
      {(tab === "live" || tab === "library") && (
        <Scout
          projects={projects}
          library={tab === "library"}
          live={() => setTab("live")}
        />
      )}
      <main hidden={tab !== "projects"}>
        <aside>
          <h4>PROJECTS</h4>
          {projects.map((item) => (
            <button
              key={item.id}
              disabled={busy}
              title={item.path}
              className={id === item.id ? "active" : ""}
              onClick={() => {
                select(item.id);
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
          <h4>WORKSPACE &nbsp; / &nbsp; INSPECTION</h4>
          <section>
            <h1>{p ? label(p.path) : "Project inspector"}</h1>
            {p && (
              <button className="primary" disabled={busy} onClick={() => run()}>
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
          {error && <p role="alert">{error}</p>}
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
                Latest inspection · {new Date(events[0].at).toLocaleString()}
              </p>
            </>
          ) : (
            <div className="empty">
              <ScanLine size={52} />
              <h2>{busy ? "Inspecting…" : "Ready for your first scan"}</h2>
              Review project setup, scripts and unfinished work.
            </div>
          )}
          <footer>
            Read-only inspection · No project scripts executed · No AI key
            needed
          </footer>
        </article>
      </main>
    </>
  );
}
