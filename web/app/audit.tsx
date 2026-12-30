"use client";
import { useEffect, useState, useRef } from "react";
import {
  SlidersHorizontal,
  Play,
  FileSearch,
  Layers,
  ScanSearch,
  Timer,
} from "lucide-react";
import { request, project, type Project, type Definition } from "./scout-types";
import { api } from "./audit-api";
import Mission from "./mission";
import Evaluation from "./ai-evaluation";
import Watson, {
  Options,
  initial,
  withoutConsent,
  optionsPayload,
} from "./watson";
import Settings, { defaults, payload, taskIds } from "./mission-settings";
import Evidence, { type Report } from "./audit-results";
import "./pixel.css";
import "./audit.css";

const modules = [
  "Atlas",
  "Sherlock",
  "Orbit",
  "SCOUT",
  "TESLA",
  "Nexus",
  "PIXEL",
  "BOLT",
];
const subtitles = [
  "Project setup",
  "Source markers",
  "CI diagnostics",
  "Browser checks",
  "Workflow drafts",
  "Business rule",
  "Visual & access",
  "Lab performance",
];
const presets = {
  Quick: {
    seconds: 30,
    items: ["Atlas", "Sherlock", "SCOUT"],
    icon: Timer,
    description: "Setup and browser baseline",
  },
  Standard: {
    seconds: 90,
    items: modules.filter((m) => m !== "Nexus"),
    icon: FileSearch,
    description: "Add CI, discovery, visual and speed checks",
  },
  Comprehensive: {
    seconds: 180,
    items: modules,
    icon: Layers,
    description: "Comprehensive · both profiles and reviewed workflows",
  },
};
type Mode = keyof typeof presets;
type Entry = Pick<Report, "id" | "scope" | "started" | "status">;
type History = { active: string[]; history: Entry[] };
export default function AuditCentre({
  projects,
  current,
  run,
}: {
  projects: Project[];
  current: number;
  run: string;
}) {
  const [custom, customize] = useState(false),
    [logName, logSelected] = useState(""),
    [requirement, write] = useState(""),
    [git, changes] = useState(""),
    [note, annotate] = useState<{ id: string; text: string; git: string }>(),
    [focusFinding, focus] = useState<string>("");
  const follow = useRef(!!run),
    logInput = useRef<HTMLInputElement>(null);

  const [watson, setWatson] = useState({ ...initial, mode: "off" });
  const [control, toggle] = useState(false),
    [config, configure] = useState(defaults);
  const [history, saveHistory] = useState<Entry[]>([]),
    [report, show] = useState<Report>(),
    [key, watch] = useState(""),
    [busy, lock] = useState(false),
    [error, say] = useState(""),
    [mode, setMode] = useState<Mode>("Quick"),
    [selected, select] = useState(presets.Quick.items),
    [budget, setBudget] = useState(30),
    [profile, setProfile] = useState("desktop"),
    [folder, setFolder] = useState(""),
    [projectId, choose] = useState(current ? String(current) : ""),
    [site, target] = useState(""),
    [samples, count] = useState(1),
    [library, list] = useState<Definition[]>([]),
    [scenario, pick] = useState(""),
    [approved, approve] = useState(false),
    [repeat, allow] = useState(false),
    [rule, setRule] = useState<Record<string, unknown> | null>(null);
  const has = (m: string) => selected.includes(m),
    browser = modules.slice(3).some(has);
  const flow = library.find((d) => String(d.id) === scenario)?.scenario;
  const activeRule = has("Nexus") ? rule : null;
  const reviewed =
    profile !== "mobile" && (has("SCOUT") || !!activeRule) ? flow : undefined;
  const url = browser ? reviewed?.url || site.trim() : "";
  const loads = url
    ? (profile === "both" ? 2 : 1) *
        (Number(has("SCOUT") || has("TESLA")) +
          Number(has("PIXEL")) +
          (has("BOLT") ? samples : 0)) +
      Number(!!reviewed)
    : 0;
  const needsRepeat =
    loads > 1 ||
    reviewed?.steps.some(
      (s, i, all) =>
        s.action === "double" ||
        all.slice(0, i).some((t) => JSON.stringify(s) === JSON.stringify(t)),
    );
  function clear() {
    approve(false);
    allow(false);
  }
  function preset(name: Mode) {
    customize(false);
    setMode(name);
    select(presets[name].items);
    setBudget(presets[name].seconds);
    setProfile(name === "Comprehensive" ? "both" : "desktop");
    count(1);
    clear();
  }
  function workflow(id: string) {
    pick(id);
    setRule(null);
    const d = library.find((x) => String(x.id) === id);
    if (!d) return;
    try {
      const saved = JSON.parse(
        localStorage.getItem(
          "aftercode.nexus.v1." + d.project_id + "." + d.id,
        ) ?? "null",
      );
      if (saved?.scenario === JSON.stringify(d.scenario) && saved.rule)
        setRule(saved.rule);
    } catch {
      say("Unable to read the saved Nexus rule. Review it in Nexus.");
    }
  }
  useEffect(() => {
    let stopped = false;
    request<Definition[]>("/library")
      .then(list)
      .catch((e) => say(String(e)));
    api<History>()
      .then((h) => {
        if (!stopped) {
          saveHistory(h.history);
          watch(run || h.active.at(-1) || h.history[0]?.id || "");
        }
      })
      .catch((e) => say(String(e)));
    return () => {
      stopped = true;
    };
  }, []);
  useEffect(() => {
    if (!key) return;
    let stopped = false,
      timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const result = await api<Report>("/" + key);
        if (stopped) return;
        show(result);
        if (follow.current) {
          follow.current = false;
          if (!location.hash.split("/")[3])
            requestAnimationFrame(() =>
              requestAnimationFrame(() =>
                document.getElementById("execution")?.scrollIntoView(),
              ),
            );
        }
        if (
          result.mission &&
          ["queued", "running"].includes(result.status) &&
          result.mission.policy.mode !== "deterministic"
        )
          toggle(true);
        if (["queued", "running"].includes(result.status)) {
          lock(true);
          timer = setTimeout(poll, 600);
          return;
        }
        const updated = await api<History>();
        if (!stopped) saveHistory(updated.history);
      } catch (e) {
        if (!stopped) say(String(e));
      }
      if (!stopped) {
        lock(false);
        watch("");
      }
    }
    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [key]);
  const missing = [
    !projectId &&
      !folder.trim() &&
      (has("Atlas") || has("Sherlock")) &&
      "project or folder",
    browser && !url && "local URL",
    has("Orbit") && !logName && "CI log",
    has("Nexus") && (!activeRule || !reviewed) && "saved desktop Nexus rule",
  ].filter(Boolean);
  const progress =
    report?.areas.filter((a) => !["running", "queued"].includes(a.status))
      .length ?? 0;
  return (
    <main className="pixel centre">
      <div className="px-head">
        <div>
          <h1>Audit Centre</h1>
        </div>
        <select
          aria-label="Audit history"
          value={report?.id ?? ""}
          onChange={(e) => {
            say("");
            focus("");
            follow.current = true;
            watch(e.target.value);
          }}
          disabled={busy}
        >
          <option value="" disabled>
            Audit history
          </option>
          {history.map((h) => (
            <option key={h.id} value={h.id}>
              {new Date(h.started).toLocaleString()} · {h.status} ·{" "}
              {h.scope.slice(0, 7)}
            </option>
          ))}
        </select>
      </div>
      <div className="mc-line">
        <button
          disabled={busy}
          aria-pressed={!control}
          onClick={() => toggle(false)}
        >
          Audit overview
        </button>
        <button aria-pressed={control} onClick={() => toggle(true)}>
          Mission Control
        </button>
      </div>
      {control && <Evaluation />}
      <form
        className="px-card"
        onChange={(e) => {
          if (!(e.target as HTMLElement).closest(".ac-consent")) clear();
        }}
        onSubmit={async (e) => {
          e.preventDefault();
          say("");
          lock(true);
          try {
            const file = new FormData(e.currentTarget).get("log");
            let log = "";
            if (has("Orbit") && file instanceof File && file.size) {
              if (file.size > 524288)
                throw Error("Select a UTF-8 CI log up to 512 KiB.");
              try {
                log = new TextDecoder("utf-8", { fatal: true }).decode(
                  await file.arrayBuffer(),
                );
              } catch {
                throw Error(
                  "Use plain UTF-8 text. For an archive, use Pipelines.",
                );
              }
              if (log.includes("\0"))
                throw Error("Binary data cannot be used as a CI log.");
            }
            if (!url && !projectId && !folder.trim() && !log)
              throw Error(
                "Select a project, folder, CI log or local application first.",
              );
            const id = await api<{ id: string }>("", {
              mode,
              modules: selected,
              atlas: control
                ? {
                    ...payload(config, taskIds(selected, profile, !!reviewed)),
                    watson: optionsPayload(watson, Number(projectId)),
                  }
                : undefined,
              project_id: Number(projectId) || null,
              directory: projectId ? "" : folder,
              log,
              url,
              devices: profile === "both" ? ["desktop", "mobile"] : [profile],
              samples: has("BOLT") ? samples : 1,
              budget_s: budget,
              scenario: reviewed ?? null,
              rule: reviewed ? activeRule : null,
              approved: !!reviewed && approved,
              repeat: !!needsRepeat && repeat,
            });
            follow.current = true;
            focus("");
            annotate({ id: id.id, text: requirement, git });
            show(undefined);
            watch(id.id);
            setWatson(withoutConsent(watson));
            configure({
              ...config,
              inference: { ...config.inference, external: false, share: false },
            });
            clear();
          } catch (e) {
            say(String(e));
            lock(false);
          }
        }}
      >
        <fieldset disabled={busy}>
          <div className="ac-modes">
            {(Object.keys(presets) as Mode[]).map((name) => {
              const p = presets[name],
                Icon = p.icon;
              return (
                <button
                  key={name}
                  type="button"
                  aria-pressed={!custom && name === mode}
                  onClick={() => preset(name)}
                >
                  <Icon size={19} />
                  <span>
                    {name === "Comprehensive" ? "Deep" : name} Check
                    <small>{p.description}</small>
                  </span>
                </button>
              );
            })}
            <button
              type="button"
              aria-pressed={custom}
              onClick={() => {
                clear();
                customize(true);
              }}
            >
              <SlidersHorizontal />
              <span>
                Custom Check<small>Choose engines and limits</small>
              </span>
            </button>
          </div>
          <h4>01 &nbsp; TARGETS</h4>
          <div className="ac-grid">
            <label>
              Project
              <select
                value={projectId}
                onChange={(e) => {
                  choose(e.target.value);
                  changes("");
                  setWatson(withoutConsent(watson));
                }}
              >
                <option value="">No registered project</option>
                {projects.map((p) => (
                  <option value={p.id} key={p.id}>
                    {project(p)} · #{p.id}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Local folder
              <input
                disabled={!!projectId}
                placeholder="Optional source directory"
                value={projectId ? "" : folder}
                onChange={(e) => setFolder(e.target.value)}
              />
            </label>
            <label>
              Local application
              <input
                type="url"
                placeholder="http://127.0.0.1:4177/"
                readOnly={!!reviewed}
                disabled={!browser}
                value={url}
                onChange={(e) => target(e.target.value)}
              />
            </label>
            <label>
              CI log · 512 KiB
              <input
                ref={logInput}
                onChange={(e) => logSelected(e.target.files?.[0]?.name || "")}
                name="log"
                type="file"
                accept=".txt,.log,text/plain"
                disabled={!has("Orbit")}
              />
            </label>
          </div>
          <button
            type="button"
            onClick={() => {
              clear();
              choose("");
              changes("");
              write("");
              logSelected("");
              if (logInput.current) logInput.current.value = "";
              setFolder("examples/tiny");
              target("");
              workflow("");
              preset("Quick");
              select(["Atlas", "Sherlock"]);
            }}
          >
            Use built-in sample
          </button>
          <details className="context">
            <summary>Requirements & Git context · optional</summary>
            <p>
              Manual review only. These notes appear beside the new result until
              you leave. They are never sent to an engine or counted as tests.
              Use a reviewed workflow below for executable expectations.
            </p>
            <label>
              Requirement or development prompt
              <textarea
                rows={3}
                maxLength={3000}
                value={requirement}
                onChange={(e) => write(e.target.value)}
              />
            </label>
            <label>
              Changed paths
              <textarea
                rows={2}
                maxLength={2000}
                value={git}
                onChange={(e) => changes(e.target.value)}
              />
            </label>
            {projectId && (
              <button
                type="button"
                onClick={async () => {
                  try {
                    const status = await api<{
                      state?: { at?: string };
                      git: boolean;
                      stale: boolean;
                      changes: Record<string, string[]>;
                    }>("/code/" + projectId + "/status");
                    if (!status.state?.at || !status.git || status.stale)
                      throw Error(
                        "Refresh the Git index in Code Intelligence first.",
                      );
                    const files = Object.keys(status.changes);
                    if (!files.length) throw Error("No indexed changes found.");
                    changes(files.join("\n").slice(0, 2000));
                    say("");
                  } catch (e) {
                    say(String(e));
                  }
                }}
              >
                Load indexed Git paths
              </button>
            )}
          </details>
          <details open={custom}>
            <summary>
              Engines & execution limits · {selected.length} selected
            </summary>
            <h4>02 &nbsp; MODULES</h4>
            <div className="ac-grid">
              {modules.map((m, i) => (
                <label className="ac-choice" key={m}>
                  <input
                    type="checkbox"
                    checked={has(m)}
                    onChange={(e) => {
                      customize(true);
                      select(
                        e.target.checked
                          ? [...selected, m]
                          : selected.filter((k) => k !== m),
                      );
                    }}
                  />
                  <span>
                    {m}
                    <small>{subtitles[i]}</small>
                  </span>
                </label>
              ))}
            </div>
            <h4>03 &nbsp; EXECUTION</h4>
            <div className="ac-grid">
              <label>
                Time budget (s)
                <input
                  type="number"
                  required
                  min={5}
                  max={300}
                  value={budget || ""}
                  onChange={(e) => setBudget(Number(e.target.value))}
                />
              </label>
              <label>
                Viewport
                <select
                  disabled={!browser}
                  value={profile}
                  onChange={(e) => setProfile(e.target.value)}
                >
                  <option value="desktop">Desktop</option>
                  <option value="mobile">Mobile</option>
                  <option value="both">Desktop + mobile</option>
                </select>
              </label>
              <label>
                BOLT samples
                <input
                  required
                  disabled={!has("BOLT")}
                  type="number"
                  min={1}
                  max={3}
                  value={samples || ""}
                  onChange={(e) => count(Number(e.target.value))}
                />
              </label>
              <label>
                Reviewed workflow
                <select
                  disabled={
                    profile === "mobile" || !(has("SCOUT") || has("Nexus"))
                  }
                  value={scenario}
                  onChange={(e) => workflow(e.target.value)}
                >
                  <option value="">Baseline only</option>
                  {library.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.scenario.name}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </details>
          {has("Nexus") && (!activeRule || !reviewed) && (
            <p>
              Nexus needs a desktop workflow and an expectation saved in Nexus
              for this exact scenario. Without both, it will be skipped.
            </p>
          )}
          {reviewed && (
            <div className="px-review">
              <strong>Desktop only · {reviewed.url}</strong>
              <ol>
                {reviewed.steps.map((s, i) => (
                  <li key={i}>
                    {s.action} · {s.by} {s.role} {s.target} {s.value}
                  </li>
                ))}
              </ol>
              {activeRule && (
                <p>Approved outcome to review · {JSON.stringify(activeRule)}</p>
              )}
            </div>
          )}
          {control && (
            <Settings
              config={config}
              set={configure}
              ids={taskIds(selected, profile, !!reviewed)}
            />
          )}
          <div className="preview">
            <h2>Execution preview</h2>
            <p>
              {selected.join(" · ") || "Select at least one engine"}
              <br />
              {has("Atlas") || has("Sherlock") ? "Read project files. " : ""}
              {has("Orbit") ? "Parse supplied logs locally. " : ""}
              {url
                ? reviewed
                  ? "Run the reviewed steps. "
                  : "Visit the page without a saved workflow. Page loads may change state. "
                : ""}
              {control && (config.mode === "assisted" || watson.useAI)
                ? "Optional inference selected. Review sharing and budgets."
                : "No model calls."}{" "}
              No project scripts or repairs.
            </p>
            {missing.length > 0 && (
              <span>
                Missing for selected checks · {missing.join(", ")}. Affected
                areas will be skipped.
              </span>
            )}
          </div>
          <div className="ac-consent">
            {reviewed && (
              <label>
                <input
                  type="checkbox"
                  checked={approved}
                  onChange={(e) => approve(e.target.checked)}
                />
                I reviewed these steps and any expectation and approve possible
                writes to this disposable target.
              </label>
            )}
            {needsRepeat && (
              <label>
                <input
                  type="checkbox"
                  checked={repeat}
                  onChange={(e) => allow(e.target.checked)}
                />
                I approve multiple loads and any repeated actions on an
                isolated, resettable app.
              </label>
            )}
          </div>
          {control && (
            <Options
              auto
              project={Number(projectId)}
              value={watson}
              set={setWatson}
            />
          )}
          <div className="ac-submit">
            <p>
              {selected.length} modules · {loads} planned browser loads ·{" "}
              {budget} s limit
              <br />
              Missing inputs will be skipped. TESLA only generates drafts. Use
              synthetic data.
            </p>
            <button
              className="primary"
              disabled={
                !selected.length ||
                !!(reviewed && !approved) ||
                !!(needsRepeat && !repeat)
              }
            >
              <Play size={15} />
              {busy ? "In progress" : "Start audit"}
            </button>
          </div>
        </fieldset>
      </form>
      {error && <p role="alert">{error}</p>}
      <div id="execution" />
      {report && note?.id === report.id && (note.text || note.git) && (
        <div className="px-card">
          <h2>Developer context · unverified</h2>
          <p>{note.text}</p>
          <pre>{note.git}</pre>
        </div>
      )}
      {busy && (
        <div className="px-card ac-submit" role="status">
          <div>
            <strong>
              {report && ["queued", "running"].includes(report.status)
                ? report.status
                : "Queueing"}{" "}
              · {progress} / {report?.areas.length ?? "…"} areas ended
            </strong>
            <progress max={report?.areas.length || 1} value={progress} />
          </div>
          {report && ["queued", "running"].includes(report.status) && (
            <button
              onClick={() =>
                api("/" + report.id + "/cancel", {}).catch((e) =>
                  say(String(e)),
                )
              }
            >
              Stop audit
            </button>
          )}
        </div>
      )}
      {report?.mission && (
        <Mission
          key={"mission-" + report.id}
          expanded={control}
          data={report.mission}
          id={report.id}
          live={busy && ["running", "queued"].includes(report.status)}
          error={say}
        />
      )}
      {report && !busy && !["queued", "running"].includes(report.status) && (
        <Watson
          key={"watson-" + report.id}
          focused={focusFinding}
          report={report}
          update={(r) =>
            show((current) => (current?.id === r.id ? r : current))
          }
        />
      )}
      {report && (!busy || ["queued", "running"].includes(report.status)) ? (
        <Evidence
          key={report.id}
          investigate={(key) => {
            focus(key);
            document.getElementById("watson")?.scrollIntoView();
          }}
          r={report}
          previous={history.filter((h) => report.previous.includes(h.id))}
          compare={(id) => watch(report.id + "?before=" + id)}
          busy={busy}
        />
      ) : (
        !busy && (
          <div className="empty">
            <ScanSearch size={27} />
            <h2>First audit</h2>Select the built-in sample and start an audit to
            inspect setup and source markers locally. No project scripts run.
          </div>
        )
      )}
    </main>
  );
}
