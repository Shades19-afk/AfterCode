import { useState, useEffect } from "react";
import { Network, History, ArrowRight, Pause, Play } from "lucide-react";
import { api } from "./audit-api";
import "./mission.css";

type Task = {
  id: string;
  objective: string;
  dependencies: string[];
  agents: string[];
  state: string;
  decision: string;
  inputs: string[];
  outputs: string[];
  priority: number;
  timeout: number;
  memory_mib: number;
  duration_ms: number;
  attempts: number;
};
type Entry = {
  elapsed_ms: number;
  sequence: number;
  kind: string;
  task: string;
  state: string;
  detail: string;
  evidence: string[];
};
type Agent = {
  id: string;
  name: string;
  kind: string;
  permissions: string[];
  tools: string[];
  recovery: string;
  description: string;
};
export type MissionData = {
  preview?: { id: string; frame: number };
  initial_dependencies?: Record<string, string[]>;
  tasks: Task[];
  events: Entry[];
  policy: {
    mode: string;
    parallel: number;
    memory_mib: number;
    max_tasks: number;
  };
  paused: boolean;
  evidence: {
    id: string;
    type: string;
    source: string;
    summary: string;
    reference: string;
    reliability: string;
    related: string[];
  }[];
  brief: string[];
  resources: {
    active: number;
    peak: number;
    reserved_mib: number;
    peak_reserved_mib: number;
    process_cpu_ms: number;
    started: number;
  };
  provider: {
    kind?: string;
    status: string;
    attempts?: number;
    input_tokens?: number;
    output_tokens?: number;
    chunks?: number;
    cached?: boolean;
  };
  proposal?: {
    tasks: {
      id: string;
      capability: string;
      dependencies: string[];
      seconds: number;
      approval: string;
      evidence: string[];
      objective: string;
      expected_output: string;
      completion: string;
    }[];
  };
  outputs: Record<
    string,
    Record<string, { status: string; evidence: string[]; findings: string[] }>
  >;
};
const pending = ["waiting", "queued", "running", "approval"];
function Graph({
  tasks,
  pick,
  current,
}: {
  tasks: Task[];
  pick: (s: string) => void;
  current: string;
}) {
  const depth = (t: Task): number =>
    Math.max(
      0,
      ...t.dependencies.map((d) => 1 + depth(tasks.find((x) => x.id === d)!)),
    );
  const levels = tasks.map(depth);
  const coords = tasks.map((_, i) => ({
    x: levels.slice(0, i).filter((l) => l === levels[i]).length * 200 + 8,
    y: levels[i] * 116 + 12,
  }));
  const pos = (d: string) => coords[tasks.findIndex((t) => t.id === d)];
  const width = Math.max(...coords.map((c) => c.x)) + 192,
    height = Math.max(...coords.map((c) => c.y)) + 88;
  return (
    <div
      className="mc-canvas"
      role="group"
      aria-label="Task dependencies"
      tabIndex={0}
    >
      <div style={{ position: "relative", width, height }}>
        <svg aria-hidden width={width} height={height}>
          {tasks.flatMap((t, i) =>
            t.dependencies.map((d) => {
              const a = pos(d),
                b = coords[i];
              return (
                <path
                  key={d + t.id}
                  stroke={
                    [d, t.id].includes(current) ? "var(--accent)" : "var(--sub)"
                  }
                  strokeWidth="2"
                  fill="none"
                  d={[
                    "M",
                    a.x + 92,
                    a.y + 76,
                    "V",
                    a.y + 96,
                    "H",
                    b.x + 92,
                    "V",
                    b.y,
                    "m-5 -6 l5 6 5 -6",
                  ].join(" ")}
                />
              );
            }),
          )}
        </svg>
        {tasks.map((t, i) => (
          <button
            type="button"
            key={t.id}
            style={{ left: coords[i].x, top: coords[i].y }}
            aria-pressed={current === t.id}
            data-state={t.state}
            onClick={() => pick(t.id)}
          >
            <span>
              {t.id}
              <small>
                {t.state} · {t.agents.join(" + ")}
              </small>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

export default function Mission({
  data: m,
  expanded,
  id,
  live,
  error,
}: {
  data: MissionData;
  expanded: boolean;
  id: string;
  live: boolean;
  error: (s: string) => void;
}) {
  const [view, change] = useState<boolean>();
  const full = view ?? expanded;
  const [selected, pick] = useState(""),
    [cursor, seek] = useState(0),
    [agents, register] = useState<Agent[]>([]);
  useEffect(() => {
    api<Agent[]>("/registry")
      .then(register)
      .catch((e) => error(String(e)));
  }, [error]);
  const command = (action: string, task?: string) => {
    error("");
    api("/" + id + "/control", { action, task }).catch((e) => error(String(e)));
  };
  const events = cursor ? m.events.slice(0, cursor) : m.events;
  const tasks = cursor
    ? m.tasks.map((t) => ({
        ...t,
        dependencies: events.some(
          (e) => e.task === "planner" && e.kind === "approved",
        )
          ? t.dependencies
          : (m.initial_dependencies?.[t.id] ?? t.dependencies),
        state: events.findLast((e) => e.task === t.id)?.state ?? "unassigned",
        decision: events.findLast((e) => e.task === t.id)?.detail ?? "",
        outputs:
          events.findLast(
            (e) => e.task === t.id && e.kind === "evidence_collected",
          )?.evidence ?? [],
      }))
    : m.tasks;
  const active =
    tasks.find((t) => t.id === selected) ??
    tasks.find((t) => ["running", "approval"].includes(t.state)) ??
    tasks[0];
  const r = m.resources,
    p = m.provider;
  function refs(ids: string[]) {
    return ids.map((key) => {
      const item = m.evidence.find((e) => e.id === key);
      return item ? (
        <div className="mc-ref" key={key}>
          <a href={item.reference} target="_blank" rel="noreferrer">
            {key} · {item.source} / {item.type}
          </a>{" "}
          · {item.reliability}
          <small>
            {item.summary}
            {item.related.length ? " · related " + item.related.join(", ") : ""}
          </small>
        </div>
      ) : null;
    });
  }
  return (
    <section className="px-card mc-panel" aria-label="Mission Control">
      <div className="px-head">
        <h2>
          <Network size={20} /> Agent Mission Control
        </h2>
        <div className="mc-line">
          <strong role="status">
            {m.policy.mode} ·{" "}
            {live ? (m.paused ? "paused" : "live") : "recorded"}
          </strong>
          <button aria-expanded={full} onClick={() => change(!full)}>
            {full ? "Compact view" : "Expand tasks"}
          </button>
          {live && (
            <button onClick={() => command(m.paused ? "resume" : "pause")}>
              {m.paused ? <Play size={16} /> : <Pause size={16} />}
              {m.paused ? "Resume" : "Pause dispatch"}
            </button>
          )}
        </div>
      </div>
      {cursor > 0 && (
        <small>
          Task states at event {cursor}. Totals and plan below reflect the final
          checkpoint.
        </small>
      )}
      <div className="ac-grid">
        <div>
          Slots · {r.active} / {m.policy.parallel}
          <small>
            Peak {r.peak} · {r.started} / {m.policy.max_tasks} starts
          </small>
        </div>
        <div>
          Reserved · {r.reserved_mib} MiB
          <small>
            Peak {r.peak_reserved_mib} / {m.policy.memory_mib} MiB
          </small>
        </div>
        <div>
          Server CPU · {r.process_cpu_ms} ms
          <small>Process total during audit</small>
        </div>
        <div>
          {p.kind ?? "Inference"} · {p.status}
          <small>
            {p.cached
              ? "Cached plan"
              : p.attempts
                ? p.attempts + " attempts · " + p.chunks + " chunks"
                : "No generation recorded"}
          </small>
          {p.input_tokens != null || p.output_tokens != null ? (
            <small>
              {p.input_tokens ?? "—"} in / {p.output_tokens ?? "—"} out · tokens
            </small>
          ) : null}
        </div>
      </div>
      {live && full && !cursor && m.preview && (
        <figure className="mc-preview" key={m.preview.id}>
          <figcaption>
            Latest browser capture · Frame {m.preview.frame}
          </figcaption>
          <img
            alt="Browser view from the current test"
            src={`/api/audits/${id}/frame/${m.preview.id}?v=${m.preview.frame}`}
            onError={(e) => {
              e.currentTarget.hidden = true;
            }}
            onLoad={(e) => {
              e.currentTarget.hidden = false;
            }}
          />
        </figure>
      )}
      {m.proposal && (
        <details className="mc-row" open={p.status === "awaiting review"}>
          <summary>Proposed order · {p.status}</summary>
          <ol>
            {m.proposal.tasks.map((t) => (
              <li key={t.id}>
                {t.id} · {t.objective} via {t.capability} · {t.seconds}s ·{" "}
                {t.approval} · after {t.dependencies.join(", ") || "none"} ·{" "}
                {t.expected_output} / {t.completion}
                {refs(t.evidence)}
              </li>
            ))}
          </ol>
          Other selected tasks keep their normal priorities.
        </details>
      )}
      {live &&
        tasks
          .filter((t) => t.state === "approval")
          .map((t) => (
            <div className="mc-line px-review" key={t.id}>
              <strong>Approval required · {t.id}</strong> {t.objective}
              <button onClick={() => command("approve", t.id)}>
                Approve {t.id}
              </button>
              <button onClick={() => command("reject", t.id)}>
                Reject {t.id}
              </button>
            </div>
          ))}
      {!full && (
        <div className="mc-line">
          <span role="status">
            {tasks.filter((t) => !pending.includes(t.state)).length} /{" "}
            {tasks.length} tasks ended · {m.evidence.length} records
          </span>
          {tasks
            .filter((t) => pending.includes(t.state))
            .map((t) => (
              <button
                key={t.id}
                onClick={() => {
                  pick(t.id);
                  change(true);
                }}
              >
                {t.id} · {t.state}
              </button>
            ))}
          <small>{events.at(-1)?.detail}</small>
        </div>
      )}
      {full && (
        <>
          {!live && (
            <label className="mc-row">
              Replay task states ·{" "}
              {cursor
                ? "event " + cursor + " of " + m.events.length
                : "final checkpoint"}
              <input
                type="range"
                aria-label="Replay task states"
                min={1}
                max={m.events.length}
                value={cursor || m.events.length}
                onChange={(e) => {
                  seek(
                    +e.target.value === m.events.length ? 0 : +e.target.value,
                  );
                  pick(m.events[+e.target.value - 1].task);
                }}
              />
            </label>
          )}
          <div className="mc-line">
            {Array.from(new Set(tasks.map((t) => t.state))).map((state) => (
              <small key={state}>
                {tasks.filter((t) => t.state === state).length} {state}
              </small>
            ))}
          </div>
          <Graph tasks={tasks} pick={pick} current={active.id} />
          <div className="mc-split">
            <div>
              <h4>INVESTIGATION · {active.id}</h4>
              <strong>{active.objective}</strong>
              <p>
                {active.state} · {active.decision}
              </p>
              <div className="mc-line">
                After{" "}
                {active.dependencies.length
                  ? active.dependencies.map((d) => (
                      <button key={d} onClick={() => pick(d)}>
                        {d}
                      </button>
                    ))
                  : "no prerequisite"}
                {live && pending.includes(active.state) && (
                  <button onClick={() => command("cancel-task", active.id)}>
                    Cancel {active.id}
                  </button>
                )}
              </div>
              {!cursor && (
                <>
                  <small>
                    Priority {active.priority} · {active.timeout}s limit ·{" "}
                    {active.memory_mib} MiB reserved when running ·{" "}
                    {active.attempts} attempts · {active.duration_ms} ms
                    recorded
                  </small>
                  <div className="mc-line">
                    {active.id === "watson" && !live && (
                      <button
                        onClick={() =>
                          document.getElementById("watson")?.scrollIntoView()
                        }
                      >
                        Open investigation
                      </button>
                    )}{" "}
                    Inputs {active.inputs.join(", ") || "—"}{" "}
                    <ArrowRight size={14} /> {active.outputs.length} evidence
                    records
                  </div>
                  {active.agents.map((a) => {
                    const info = agents.find((x) => x.id === a),
                      output = m.outputs[active.id]?.[a];
                    return (
                      <details className="mc-row" key={active.id + a}>
                        <summary>
                          {info?.name ?? a} · {output?.status ?? active.state} ·{" "}
                          {output?.findings.length ?? 0} findings
                        </summary>
                        {info && (
                          <small>
                            {info.description} · {info.kind} ·{" "}
                            {info.tools.join(", ")} ·{" "}
                            {info.permissions.join(", ")}. {info.recovery}
                          </small>
                        )}
                        {refs(
                          output?.evidence ??
                            (a === "planner" || a === "watson"
                              ? active.outputs
                              : []),
                        )}
                      </details>
                    );
                  })}
                  {active.inputs.length > 0 && (
                    <details className="mc-row">
                      <summary>Input evidence</summary>
                      {refs(active.inputs)}
                    </details>
                  )}
                </>
              )}
            </div>
            <div>
              <h4>
                <History size={14} /> EXECUTION TIMELINE
              </h4>
              <ol className="mc-events" aria-label="Execution timeline">
                {events
                  .slice()
                  .reverse()
                  .map((e) => (
                    <li key={e.sequence}>
                      <button onClick={() => pick(e.task)}>
                        <span>
                          {e.elapsed_ms} ms · {e.task} /{" "}
                          {e.kind.replaceAll("_", " ")}
                          <small>{e.detail}</small>
                        </span>
                      </button>
                    </li>
                  ))}
              </ol>
            </div>
          </div>
          {m.brief.length > 0 && (
            <details className="mc-row">
              <summary>
                Local investigation brief · {m.brief.length} records
              </summary>
              <p>
                Verify confirmed findings first. Recover incomplete observations
                before interpreting warnings.
              </p>
              {refs(m.brief)}
            </details>
          )}
        </>
      )}
    </section>
  );
}
