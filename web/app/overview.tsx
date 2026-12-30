import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  ArrowRight,
  Box,
  FolderOpen,
  Monitor,
  ScanLine,
  BookOpen,
  ChevronRight,
  LockKeyhole,
  CircleAlert,
  type LucideIcon,
  History,
  Hourglass,
  ListChecks,
  Clock3,
  Terminal,
  Activity,
} from "lucide-react";
import { api } from "./audit-api";
import { navigate } from "./shell";
import { project as name } from "./scout-types";
import type { Project } from "./page";
import type { Report } from "./audit-results";
export type Summary = Pick<
  Report,
  | "id"
  | "started"
  | "mode"
  | "duration"
  | "scope"
  | "project"
  | "status"
  | "target"
> & {
  tested: number;
  total: number;
  confirmed: number;
  warnings: number;
  pending: number;
};
type Check = { name: string; state: string; detail: string };
const time = (value: string) =>
  new Date(value).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
export function Environment() {
  const [data, set] = useState<Check[]>(),
    [error, say] = useState(""),
    [version, refresh] = useState(0);
  useEffect(() => {
    let mounted = true;
    set(undefined);
    say("");
    api<Check[]>("/workspace/doctor")
      .then((rows) => mounted && set(rows))
      .catch((e) => mounted && say(String(e)));
    return () => {
      mounted = false;
    };
  }, [version]);
  return (
    <main className="desk">
      <div className="row">
        <h1>Environment</h1>
        <button disabled={!data && !error} onClick={() => refresh(version + 1)}>
          Check again
        </button>
      </div>
      <p>
        Local prerequisites only. No provider requests, downloads or project
        commands.
      </p>
      {error ? (
        <p role="alert">{error}</p>
      ) : !data ? (
        <p role="status">Checking local prerequisites…</p>
      ) : (
        <div className="surface checks">
          {data.map((d) => (
            <div key={d.name}>
              <strong>{d.name}</strong>
              <span className={"tag " + d.state}>{d.state}</span>
              <p>{d.detail}</p>
            </div>
          ))}
        </div>
      )}
      <button onClick={() => navigate("ai")}>
        AI Settings <ArrowRight />
      </button>
    </main>
  );
}
function Welcome({ skip }: { skip: () => void }) {
  return (
    <div className="welcome">
      <div className="welcome-copy">
        <div className="eyebrow">
          <span /> QUICK START
        </div>
        <h2>Run your first check</h2>
        <p>
          Find a real defect in a sample app or inspect your own project. No API
          key needed.
        </p>
        <div className="row">
          <button className="primary" onClick={() => navigate("sample")}>
            <BookOpen />{" "}
            {localStorage.getItem("ac.guide")
              ? "Resume walkthrough"
              : "Start walkthrough"}
          </button>
          <button className="quiet" onClick={skip}>
            Skip guide
          </button>
        </div>
      </div>
      <img src="/layers.svg" alt="" />
    </div>
  );
}
function Choices() {
  return (
    <div className="choices">
      {(
        [
          [
            "sample",
            "Try a sample application",
            "Compare a broken app with its fix.",
            Box,
          ],
          [
            "projects",
            "Inspect my local project",
            "Check setup and source files.",
            FolderOpen,
          ],
          [
            "live",
            "Test a running local app",
            "Open a URL in an isolated browser.",
            Monitor,
          ],
        ] as const
      ).map(([route, title, desc, Icon]) => (
        <button key={route} onClick={() => navigate(route)}>
          <span className="tile">
            <Icon />
          </span>
          <span>
            {title}
            <small>{desc}</small>
          </span>
          <ArrowUpRight />
        </button>
      ))}
    </div>
  );
}
function Trend({ runs }: { runs: Summary[] }) {
  const [metric, set] = useState<"confirmed" | "warnings">("confirmed"),
    [focus, inspect] = useState<Summary>();
  const same = runs
    .filter((r) => r.scope === runs[0].scope)
    .slice(0, 12)
    .reverse();
  const max = Math.max(1, ...same.map((r) => r[metric]));
  const active = focus || same[same.length - 1];
  return (
    <div className="surface trend">
      <div className="row">
        <h2>Same-scope history</h2>
        <select
          aria-label="Trend metric"
          value={metric}
          onChange={(e) => set(e.target.value as typeof metric)}
        >
          <option value="confirmed">Confirmed</option>
          <option value="warnings">Warnings</option>
        </select>
      </div>
      {same.length < 2 ? (
        <p>Run this scope again to compare recorded findings.</p>
      ) : (
        <>
          <div className="bars">
            {same.map((r) => {
              const text =
                time(r.started) +
                " · " +
                r[metric] +
                " " +
                metric +
                " · " +
                r.tested +
                "/" +
                r.total +
                " tested · " +
                r.status;
              return (
                <button
                  key={r.id}
                  aria-label={text}
                  title={text}
                  onFocus={() => inspect(r)}
                  onMouseEnter={() => inspect(r)}
                  onClick={() => navigate("audit/" + r.id)}
                >
                  <span
                    style={{
                      height: Math.max(3, (100 * r[metric]) / max) + "%",
                    }}
                  />
                </button>
              );
            })}
          </div>
          <small>
            {time(active.started)} · {active[metric]} {metric} · {active.tested}
            /{active.total} tested · {active.status}
          </small>
        </>
      )}
    </div>
  );
}
function Latest({ item, runs }: { item: Summary; runs: Summary[] }) {
  const [report, set] = useState<Report>(),
    [error, say] = useState("");
  useEffect(() => {
    let current = true;
    api<Report>("/" + item.id)
      .then((r) => current && set(r))
      .catch((e) => current && say(String(e)));
    return () => {
      current = false;
    };
  }, [item]);
  const findings = report?.areas
    .flatMap((a) => a.findings)
    .sort((a, b) => a.level.localeCompare(b.level))
    .slice(0, 5);
  const action = item.pending
    ? "Review pending approvals"
    : item.status === "running" || item.status === "queued"
      ? "Watch execution"
      : item.confirmed
        ? "Investigate confirmed failures"
        : item.warnings
          ? "Review warnings"
          : item.tested !== item.total || item.status !== "complete"
            ? "Recover incomplete checks"
            : "Review tested scope";
  return (
    <>
      <div className="surface">
        <div className="row">
          <h2>Latest audit</h2>
          <small>
            {time(item.started)} · {item.status}
          </small>
        </div>
        <div className="metrics">
          {(
            [
              ["Confirmed", item.confirmed, CircleAlert],
              ["Warnings", item.warnings, CircleAlert],
              ["Areas tested", item.tested + "/" + item.total, ListChecks],
              ["Awaiting approval", item.pending, Hourglass],
            ] satisfies [string, string | number, LucideIcon][]
          ).map(([label, n, Icon]) => (
            <div key={label}>
              <Icon />
              {label}
              <strong>{n}</strong>
            </div>
          ))}
        </div>
        <div className="row">
          <button onClick={() => navigate("audit/" + item.id)}>
            {action}
            <ArrowRight />
          </button>
          {report?.comparison && (
            <span>
              {report.comparison.new.length} new ·{" "}
              {report.comparison.recurring.length} recurring ·{" "}
              {report.comparison.unverified.length} unverified
            </span>
          )}
        </div>
        {report && (
          <p>
            {report.areas
              .filter((a) => a.status !== "tested")
              .map((a) => [a.module, a.profile, a.status].join(" "))
              .join(" · ") || "Only selected checks are represented."}{" "}
            This audit cannot establish release readiness.
          </p>
        )}
        {error ? (
          <p role="alert">{error}</p>
        ) : !report ? (
          <p role="status">Reading evidence…</p>
        ) : (
          findings?.map((f, i) => (
            <button
              className="report-row"
              key={i}
              onClick={() => navigate("audit/" + item.id + "/" + f.fingerprint)}
            >
              <span className={"tag " + f.level}>{f.level}</span>
              <span>{f.title}</span>
              <small>
                {f.module} · {f.profile}
              </small>
              <ChevronRight />
            </button>
          ))
        )}
      </div>
      <div className="split">
        <Trend runs={runs} />
        <div className="surface">
          <h2>Tested areas</h2>
          {report?.areas.map((a, i) => (
            <div className="row detail" key={i}>
              <span>
                {a.module} {a.profile} · {a.phase}
              </span>
              <small>
                {a.status} · {a.findings.length} findings
              </small>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
export default function Overview({
  project,
  reports,
}: {
  project?: Project;
  reports: boolean;
}) {
  const [data, set] = useState<Summary[]>(),
    [error, say] = useState(""),
    [query, search] = useState(""),
    [version, refresh] = useState(0),
    [skip, hide] = useState(() => localStorage.getItem("ac.skip") === "yes"),
    [repairs, count] = useState<number>();
  useEffect(() => {
    let current = true,
      t: ReturnType<typeof setTimeout>;
    say("");
    async function read() {
      try {
        const rows = await api<Summary[]>("/workspace/overview");
        if (current) {
          set(rows);
          if (rows.some((r) => ["running", "queued"].includes(r.status)))
            t = setTimeout(read, 2000);
        }
      } catch (e) {
        if (current) say(String(e));
      }
    }
    read();
    if (project && !reports)
      api<{ history: unknown[] }>("/forge/" + project.id + "/library")
        .then((r) => current && count(r.history.length))
        .catch(() => current && count(undefined));
    return () => {
      current = false;
      clearTimeout(t);
    };
  }, [project, reports, version]);
  const runs =
    data?.filter((r) => reports || r.project === (project?.id ?? null)) || [];
  const filtered = runs.filter((r) =>
    [r.mode, r.status, r.target, r.scope, r.project && "#" + r.project]
      .join(" ")
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  const events = project?.events || [],
    issues = events.filter((e) => ["warn", "error"].includes(e.status));
  const welcome = !reports && !project && data && !runs.length;
  return (
    <main className="desk">
      <div className="row head">
        <div>
          <h1>
            {reports ? "Report Centre" : project ? name(project) : "Overview"}
          </h1>
          <p>
            {reports
              ? "All retained audits · open a run for evidence, exports and comparisons."
              : project
                ? project.path
                : "Local workspace"}
          </p>
        </div>
        <button className="primary" onClick={() => navigate("audit")}>
          <ScanLine /> Check my app
        </button>
      </div>
      {error ? (
        <div role="alert">
          {error}
          <button onClick={() => refresh(version + 1)}>Try again</button>
        </div>
      ) : !data ? (
        <p role="status">Reading audit history…</p>
      ) : (
        <>
          {welcome && !skip && (
            <Welcome
              skip={() => {
                localStorage.setItem("ac.skip", "yes");
                hide(true);
              }}
            />
          )}
          {welcome && (
            <>
              <h2>Choose a starting point</h2>
              <Choices />
            </>
          )}
          {!reports && project && (
            <div className="surface">
              <div className="row">
                <h2>Source inspection</h2>
                <small>
                  {project.framework} · {project.manager}
                </small>
              </div>
              <p>
                {events.length
                  ? time(events[0].at) +
                    " · " +
                    events.length +
                    " checks · " +
                    issues.length +
                    " to review · " +
                    events.filter((e) => e.status === "skip").length +
                    " skipped"
                  : "No static inspection recorded."}
              </p>
              {issues.slice(0, 3).map((e, i) => (
                <button
                  className="report-row"
                  key={i}
                  onClick={() => navigate("projects")}
                >
                  <span className="tag warning">{e.status}</span>
                  <span>{e.check}</span>
                  <code>{e.location}</code>
                  <ChevronRight />
                </button>
              ))}
              <div className="row">
                <button onClick={() => navigate("projects")}>
                  Open inspection
                </button>
                {repairs !== undefined && (
                  <button onClick={() => navigate("forge")}>
                    Proposal history · {repairs}
                  </button>
                )}
              </div>
            </div>
          )}
          {!reports && runs.length > 0 && <Latest item={runs[0]} runs={runs} />}
          <div className={welcome ? "split" : ""}>
            <div className="surface">
              <div className="row">
                <h2>
                  <History /> {reports ? "Audit history" : "Recent audits"}
                </h2>
                {!reports && !!data.length && (
                  <button className="quiet" onClick={() => navigate("reports")}>
                    View all <ArrowRight />
                  </button>
                )}
                {reports && (
                  <input
                    type="search"
                    placeholder="Mode, status, scope or #project"
                    aria-label="Filter audits"
                    value={query}
                    onChange={(e) => search(e.target.value)}
                  />
                )}
              </div>
              {!filtered.length && (
                <div className="blank">
                  <Clock3 />
                  <div>
                    <strong>{query ? "No matches" : "No audits yet"}</strong>
                    <p>
                      {query
                        ? "Try a different filter."
                        : "Start an audit to track findings and compare runs."}
                    </p>
                  </div>
                </div>
              )}
              {filtered.slice(0, reports ? 48 : 5).map((r) => (
                <button
                  className="report-row"
                  key={r.id}
                  onClick={() => navigate("audit/" + r.id)}
                >
                  <span className="tag">{r.status}</span>
                  <span>
                    {r.mode} · {r.project ? "#" + r.project : "unlinked"} ·{" "}
                    {r.scope.slice(0, 6)}
                    <small>
                      {r.confirmed} confirmed · {r.warnings} warnings ·{" "}
                      {r.tested}/{r.total} tested
                    </small>
                  </span>
                  <small>{time(r.started)}</small>
                  <ChevronRight />
                </button>
              ))}
            </div>
            {welcome && (
              <div className="surface">
                <h2>
                  <Terminal /> Execution settings
                </h2>
                <div className="row detail">
                  <LockKeyhole /> Project access <span>Read-only scans</span>
                </div>
                <div className="row detail">
                  <Activity /> Default planner <span>Deterministic</span>
                </div>
                <button
                  className="quiet"
                  onClick={() => navigate("environment")}
                >
                  Check environment <ArrowRight />
                </button>
              </div>
            )}
          </div>
        </>
      )}
    </main>
  );
}
