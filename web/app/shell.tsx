import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  LayoutDashboard,
  FolderClosed,
  ClipboardCheck,
  History,
  Waypoints,
  MonitorPlay,
  ListChecks,
  ScanEye,
  Gauge,
  Library,
  Workflow,
  CodeXml,
  GitPullRequest,
  Settings2,
  Terminal,
  SlidersHorizontal,
  CircleHelp,
  Search,
  Bell,
  PanelLeft,
  ChevronsUpDown,
  ArrowRight,
  X,
  Menu,
  Command,
  CircleDot,
  BookOpen,
  PanelLeftOpen,
  type LucideIcon,
} from "lucide-react";
import { project, type Project } from "./scout-types";
import { api } from "./audit-api";
import type { Summary } from "./overview";

type Destination = [string, string, LucideIcon, string];
const groups: Record<string, Destination[]> = {
  Workspace: [
    [
      "overview",
      "Overview",
      LayoutDashboard,
      "Review the latest audit for the selected project. A tested area can still contain failures. Only audits with the same scope can establish a change.",
    ],
    [
      "projects",
      "Projects",
      FolderClosed,
      "Register a folder on this computer to inspect setup and source markers. No scripts run. Compare two inspections to see what changed.",
    ],
    [
      "audit",
      "Audit Centre",
      ClipboardCheck,
      "Preview an ATLAS run, choose modules and approve repeated loads separately. Use Mission Control for dependency limits, optional inference and execution controls. Open a completed report to investigate with WATSON.",
    ],
    [
      "reports",
      "Report Centre",
      History,
      "Browse retained audit checkpoints across projects. Select a run for evidence, comparison and JSON or Markdown export. Standalone tests keep their own history.",
    ],
  ],
  Testing: [
    [
      "auto",
      "Auto Test",
      Waypoints,
      "TESLA discovers controls on an authorized page. Review each proposed workflow before running it. Reproduction needs a separate resettable fixture.",
    ],
    [
      "live",
      "Live Testing",
      MonitorPlay,
      "SCOUT samples browser frames. Start with a read-only baseline. Stop from the active run. Recorded video can include visible secrets.",
    ],
    [
      "nexus",
      "Business Logic",
      ListChecks,
      "Choose a saved workflow, define a Nexus outcome and review before running. Missing observations are inconclusive.",
    ],
    [
      "pixel",
      "Visual Testing",
      ScanEye,
      "PIXEL checks viewport layout, focus and accessibility. Inspect marked captures and manually confirm heuristic signals.",
    ],
    [
      "bolt",
      "Performance",
      Gauge,
      "BOLT measures local loads against budgets. Compare like workloads. Repeated visits need approval.",
    ],
    [
      "library",
      "Test Library",
      Library,
      "Save reviewed steps and exact expectations. Use disposable data. Loading a scenario does not run it.",
    ],
  ],
  Investigation: [
    [
      "pipelines",
      "Pipelines",
      Workflow,
      "Import a sanitized CI log for ORBIT. Check linked lines before accepting a probable cause. No CI jobs run.",
    ],
    [
      "code",
      "Code Intelligence",
      CodeXml,
      "Index a registered project explicitly. Refresh stale results before relying on a source excerpt.",
    ],
    [
      "forge",
      "Repair Proposals",
      GitPullRequest,
      "FORGE requires a reviewed target, local model and separate approvals. Proposals use isolated copies. No application or independent verification.",
    ],
  ],
  System: [
    [
      "ai",
      "AI Settings",
      Settings2,
      "Keep local-only enabled for offline use. Review what a provider can receive, credentials and budgets before requesting inference.",
    ],
    [
      "environment",
      "Environment",
      Terminal,
      "Check local prerequisites without launching tests or contacting model providers.",
    ],
    [
      "preferences",
      "Preferences",
      SlidersHorizontal,
      "Choose a theme for this browser or return to the sample.",
    ],
    [
      "help",
      "Help",
      CircleHelp,
      "Use the command menu to jump to any workspace. Ctrl or Cmd + K opens search. Escape dismisses a dialog.",
    ],
  ],
};
const sample: Destination = [
  "sample",
  "Guided sample",
  BookOpen,
  "Run the supplied Field notes assertion on two local variants. Only the exact assertion is verified.",
];
const routes = [...Object.values(groups).flat(), sample];
export const navigate = (to: string) => {
  location.hash = "/" + to;
};
export function readRoute() {
  const [key, id] = location.hash.slice(2).split("/");
  return {
    tab: routes.some(([v]) => v === key) ? key : "overview",
    run: /^[a-f0-9]{32}$/.test(id) ? id : "",
  };
}
type Theme = "dark" | "light" | "system";
export function Help({ tab }: { tab: string }) {
  const [theme, change] = useState<Theme>("system");
  useEffect(
    () => change((localStorage.getItem("ac.theme") as Theme) || "system"),
    [],
  );
  return (
    <main className="desk">
      <h1>{tab === "help" ? "Help & shortcuts" : "Preferences"}</h1>
      {tab === "preferences" && (
        <div className="surface">
          <h2>Appearance</h2>
          <div className="row">
            {(["dark", "light", "system"] as const).map((t) => (
              <button
                key={t}
                aria-pressed={theme === t}
                onClick={() => {
                  change(t);
                  localStorage.setItem("ac.theme", t);
                  document.documentElement.dataset.theme = t;
                }}
              >
                {t[0].toUpperCase() + t.slice(1)}
              </button>
            ))}
          </div>
        </div>
      )}
      <div className="surface">
        <h2>Getting started</h2>
        <p>
          Use Ctrl / Cmd + K to search actions, Alt + A for Audit Centre and
          Escape to close dialogs. Skipping the guide keeps saved results.
          Restarting the walkthrough leaves run history intact.
        </p>
        <div className="row">
          <button onClick={() => navigate("sample")}>Resume walkthrough</button>
          <button
            onClick={() => {
              localStorage.removeItem("ac.guide");
              localStorage.removeItem("ac.skip");
              navigate("sample");
            }}
          >
            Restart walkthrough
          </button>
        </div>
      </div>
      <div className="surface">
        <h2>Local data & consent</h2>
        <p>
          Reports and artifacts stay on this machine. Project selection and
          guide progress stay in this browser. Only test authorized disposable
          targets. Even a page load can change server state. Leaving a view does
          not stop a run. Return to the active job and choose Stop or Cancel.
        </p>
        <p>
          AI is optional. External providers can receive reviewed context when
          enabled. Inspect logs, screenshots and patches for secrets before
          sharing. A passing check covers only its assertion.
        </p>
        <button onClick={() => navigate("environment")}>
          Check environment
        </button>
      </div>
      {tab === "help" &&
        routes.slice(1, -3).map(([key, title, , info]) => (
          <details className="reference" key={key}>
            <summary>{title}</summary>
            <p>{info}</p>
            <button onClick={() => navigate(key)}>Open {title}</button>
          </details>
        ))}
    </main>
  );
}

export function Shell({
  tab,
  projects,
  selected,
  select,
  children,
}: {
  tab: string;
  projects: Project[];
  selected: number;
  select: (id: number) => void;
  children: ReactNode;
}) {
  const [small, collapse] = useState(false),
    [panel, open] = useState(""),
    [query, search] = useState(""),
    [alerts, update] = useState<Summary[]>([]),
    [error, fail] = useState("");
  const dialog = useRef<HTMLDialogElement>(null),
    content = useRef<HTMLDivElement>(null);
  const current = projects.find((p) => p.id === selected);
  const [, label, , tip] = routes.find(([k]) => k === tab)!;
  const section =
    Object.keys(groups).find((g) => groups[g].some(([k]) => k === tab)) ||
    "Workspace";
  useEffect(() => {
    collapse(localStorage.getItem("ac.rail") === "small");
    const keys = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        open((v) => (v === "Search" ? "" : "Search"));
      }
      if (e.altKey && e.key.toLowerCase() === "a") {
        e.preventDefault();
        open("");
        navigate("audit");
      }
    };
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  }, []);
  useEffect(() => {
    document.title = label + " · AfterCode";
    open("");
    window.scrollTo(0, 0);
    content.current?.focus({ preventScroll: true });
  }, [tab]);
  useEffect(() => {
    const d = dialog.current!;
    if (panel) {
      d.showModal();
      d.querySelector("input")?.focus();
    } else {
      d.close();
      search("");
    }
  }, [panel]);
  useEffect(() => {
    let stop = false,
      timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const data = await api<Summary[]>("/workspace/overview");
        if (!stop) {
          update(data);
          fail("");
          if (data.some((r) => ["queued", "running"].includes(r.status)))
            timer = setTimeout(load, 3000);
        }
      } catch (e) {
        if (!stop) fail(String(e));
      }
    }
    if (panel === "Activity" || tab !== "overview") load();
    else update([]);
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [tab, panel]);
  function go(key: string) {
    open("");
    navigate(key);
  }
  const nav = (drawer: boolean) => (
    <div className="rail">
      <div className="brand">
        <img src="/mark.svg" width="30" height="30" alt="" />
        <span>AfterCode</span>
        {drawer && (
          <button aria-label="Close menu" onClick={() => open("")}>
            <X />
          </button>
        )}
      </div>
      <button
        className="switch"
        aria-label={
          (current ? project(current) : "Local workspace") + " · Switch project"
        }
        title={current?.path || "Local workspace"}
        onClick={() => open("Projects")}
      >
        <span className="avatar" aria-hidden="true">
          {current ? (
            project(current)?.slice(0, 1).toUpperCase()
          ) : (
            <Terminal size={15} />
          )}
        </span>
        <span>{current ? project(current) : "Local workspace"}</span>
        <ChevronsUpDown size={15} />
      </button>
      <nav aria-label="Workspace">
        {Object.entries(groups).map(([g, items]) => (
          <div key={g}>
            <div className="group">{g}</div>
            {items.map(([key, name, Icon]) => (
              <button
                aria-label={name}
                title={name}
                key={key}
                aria-current={tab === key ? "page" : undefined}
                onClick={() => go(key)}
              >
                <Icon />
                <span>{name}</span>
              </button>
            ))}
          </div>
        ))}
      </nav>
      <div className="rail-foot">
        <CircleDot size={14} /> <span>Local session</span>
      </div>
    </div>
  );
  const actions: Destination[] = [
    ["audit", "Check my app", ClipboardCheck, ""],
    ...routes,
  ];
  const filtered = actions.filter(([, name, , hint]) =>
    (name + " " + hint).toLowerCase().includes(query.trim().toLowerCase()),
  );
  const pending = alerts.filter(
    (r) => r.pending || ["queued", "running"].includes(r.status),
  );
  return (
    <div className={"shell" + (small ? " compact" : "")}>
      <a
        href="#workspace"
        className="skip"
        onClick={(e) => {
          e.preventDefault();
          content.current?.focus();
        }}
      >
        Skip to workspace
      </a>
      <div className="desktop">{nav(false)}</div>
      <div className="frame">
        <div className="topbar">
          <button
            className="toggle"
            aria-label={small ? "Expand navigation" : "Collapse navigation"}
            onClick={() => {
              collapse(!small);
              localStorage.setItem("ac.rail", small ? "wide" : "small");
            }}
          >
            {small ? <PanelLeftOpen /> : <PanelLeft />}
          </button>
          <button
            className="burger"
            aria-label="Open navigation"
            onClick={() => open("Menu")}
          >
            <Menu />
          </button>
          <span className="crumb">
            {section} <span>/</span>
          </span>
          <span className="title">{label}</span>
          <button
            className="search"
            aria-label="Search actions K"
            aria-keyshortcuts="Control+k Meta+k"
            onClick={() => open("Search")}
          >
            <Search />
            <span>Search actions</span>
            <kbd aria-hidden="true">
              <Command size={12} /> K
            </kbd>
          </button>
          <button
            aria-label="Recent activity"
            title="Recent activity"
            onClick={() => open("Activity")}
          >
            <Bell />
            {pending.length > 0 && (
              <span className="badge">{pending.length}</span>
            )}
          </button>
          <button aria-label="Page help" onClick={() => open("Page help")}>
            <CircleHelp />
          </button>
        </div>
        <div ref={content} id="workspace" tabIndex={-1}>
          {children}
        </div>
      </div>
      <dialog
        className={panel === "Menu" ? "drawer" : "palette"}
        ref={dialog}
        aria-label={panel || "Actions"}
        onCancel={() => open("")}
        onClick={(e) => {
          if (e.target === dialog.current) open("");
        }}
      >
        {panel === "Menu" ? (
          nav(true)
        ) : (
          <div>
            <div className="row">
              <h2>{panel === "Page help" ? label : panel}</h2>
              <button aria-label="Close dialog" onClick={() => open("")}>
                <X />
              </button>
            </div>
            {panel === "Search" && (
              <>
                <input
                  type="search"
                  aria-label="Search actions"
                  placeholder="Find a tool or action…"
                  value={query}
                  onChange={(e) => search(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && filtered.length)
                      go(filtered[0][0]);
                    if (e.key === "ArrowDown")
                      dialog.current
                        ?.querySelector<HTMLButtonElement>(".option")
                        ?.focus();
                  }}
                />
                {!filtered.length && <p>No matching actions.</p>}
                {filtered.map(([key, name, Icon]) => (
                  <button key={name} className="option" onClick={() => go(key)}>
                    <Icon />
                    {name}
                  </button>
                ))}
              </>
            )}
            {panel === "Projects" && (
              <>
                <p>Recent projects · stored on this computer</p>
                {projects.map((p) => (
                  <button
                    className="option"
                    key={p.id}
                    aria-pressed={selected === p.id}
                    onClick={() => {
                      select(p.id);
                      go("overview");
                    }}
                  >
                    <FolderClosed />
                    {p.path}
                  </button>
                ))}
                <button className="option" onClick={() => go("projects")}>
                  Add a local project <ArrowRight />
                </button>
              </>
            )}
            {panel === "Activity" && (
              <>
                {error ? (
                  <p role="alert">{error}</p>
                ) : !alerts.length ? (
                  <p>No recent audits.</p>
                ) : (
                  alerts.slice(0, 8).map((r) => (
                    <button
                      className="option"
                      key={r.id}
                      onClick={() => go("audit/" + r.id)}
                    >
                      {new Date(r.started).toLocaleString()} · {r.status} ·{" "}
                      {r.pending
                        ? r.pending + " awaiting approval"
                        : r.confirmed + " confirmed"}
                    </button>
                  ))
                )}
                <button onClick={() => go("reports")}>All audit reports</button>
              </>
            )}
            {panel === "Page help" && (
              <>
                <p>{tip}</p>
                <button onClick={() => go("help")}>
                  Help & shortcuts <ArrowRight />
                </button>
              </>
            )}
          </div>
        )}
      </dialog>
    </div>
  );
}
