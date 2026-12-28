import { useState } from "react";
import { Download, ChartNoAxesCombined } from "lucide-react";

type Point = [number, number];
type Values = Record<string, number>;
type Sample = {
  status: string;
  notes: string[];
  unsupported?: string[];
  metrics?: Values;
  steps: {
    action: string;
    step: number;
    cycle: number;
    latency?: number;
    status: string;
    start: number;
  }[];
  timeline?: {
    frames: Point[];
    shifts: Point[];
    events: Point[];
    tasks: Point[];
    loaf: Point[];
    scrolls: number[];
  };
  network?: {
    resource: string;
    start: number;
    duration: number;
    kind: string;
    bytes: number | null;
    cached: boolean;
    status: number;
    method: string;
    blocking: boolean;
  }[];
};
type Change = {
  before: number;
  after: number;
  delta: number;
  percent: number | null;
  label: string;
  band: number;
};
type Group = {
  device: string;
  cache: string;
  complete: boolean;
  signature: string;
  samples: Sample[];
  stats: Record<
    string,
    {
      median: number;
      n: number;
      mad: number;
      low: number;
      high: number;
      outliers: number[];
    }
  >;
  warnings: {
    title: string;
    severity: string;
    confidence: string;
    where: string;
    evidence: string;
    cause: string;
    fix: string;
    verify: string;
    samples: number[];
  }[];
  budgets: Record<
    string,
    {
      result: string;
      limit: number;
      advice?: string;
      severity?: string;
      confidence?: string;
    }
  >;
  pixel?: { count: number; categories: string[]; started: string; id: string };
  history?: { id: string; started: string; medians: Values }[];
  comparison?: { id: string; metrics: Record<string, Change>; new: string[] };
};
export type Report = {
  id: string;
  target: string;
  started: string;
  kind: string;
  browser: string;
  duration_ms: number;
  status: string;
  error?: string;
  completed: number;
  total: number;
  settings: {
    samples: number;
    cpu: number;
    latency_ms: number;
    cycles: number;
  };
  groups: Group[];
};

export const labels: Record<string, string> = {
  load: "Page load",
  fcp: "FCP",
  lcp: "LCP",
  cls: "CLS",
  ttfb: "TTFB",
  dom: "DOM ready",
  transfer: "Transferred",
  javascript: "JS transfer",
  api: "Slowest API",
  interaction: "Action to frame",
  event: "Longest input event",
  script: "Script time",
  cpu: "Renderer task time",
  heap: "JS heap",
  layout: "Layout time",
  requests: "Requests",
  hits: "Warm hits",
  nodes: "DOM nodes",
  tasks: "Long tasks",
  longest: "Longest task",
  animations: "Active animations",
  frame95: "Frame p95",
  dropped: "Est. missed frames",
  smooth: "Smooth scroll",
  scrollDrops: "Est. scroll misses",
};
export const unit = (k: string) =>
  ["transfer", "heap", "javascript"].includes(k)
    ? "B"
    : k === "smooth"
      ? "%"
      : [
            "cls",
            "hits",
            "nodes",
            "animations",
            "tasks",
            "requests",
            "dropped",
            "scrollDrops",
          ].includes(k)
        ? ""
        : "ms";
const num = (n: number) =>
  Number(n.toFixed(4)).toLocaleString("en-US", { maximumFractionDigits: 4 });
const fmt = (k: string, v?: number | null) =>
  v == null ? "—" : num(v) + " " + unit(k);
const profile = (g: Group) => g.device + " · " + g.cache;
const diff = (k: string, d: Change) =>
  fmt(k, d.before) +
  " → " +
  fmt(k, d.after) +
  " · Δ " +
  fmt(k, d.delta) +
  (d.percent === null ? "" : " (" + d.percent + "%)") +
  " · " +
  d.label;
const date = (s: string) => new Date(s).toLocaleString();

function download(r: Report, md: boolean) {
  const lines = [
    "# BOLT · " + r.status,
    r.kind,
    r.started + " · " + r.target,
    "Browser " + (r.browser ?? "unavailable"),
    JSON.stringify(r.settings),
    r.error || "",
  ];
  for (const g of r.groups) {
    lines.push(
      "## " + profile(g) + (g.complete ? "" : " · incomplete"),
      "### Laboratory medians",
    );
    for (const [k, s] of Object.entries(g.stats))
      lines.push(
        "- " +
          labels[k] +
          " " +
          fmt(k, s.median) +
          " · n=" +
          s.n +
          " · MAD " +
          fmt(k, s.mad) +
          " · range " +
          s.low +
          "–" +
          s.high +
          " · outliers " +
          (s.outliers.join(", ") || "none"),
      );
    lines.push("### Explicit budgets");
    for (const [k, b] of Object.entries(g.budgets))
      lines.push(
        "- " +
          labels[k] +
          " ≤ " +
          fmt(k, b.limit) +
          " · " +
          b.result +
          (b.advice
            ? " · " +
              b.severity +
              " severity · " +
              b.confidence +
              " confidence · " +
              b.advice
            : ""),
      );
    lines.push("### Heuristic warnings");
    for (const w of g.warnings)
      lines.push(
        "#### " +
          w.title +
          " · " +
          w.severity +
          " · " +
          w.confidence +
          " confidence",
        w.where + " · " + w.evidence + " · samples " + w.samples.join(", "),
        w.cause + ". " + w.fix + " " + w.verify,
      );
    if (g.pixel)
      lines.push(
        "Related PIXEL " +
          g.pixel.id +
          " · " +
          g.pixel.count +
          " findings · " +
          g.pixel.categories.join(", "),
      );
    if (g.comparison)
      lines.push(
        "### Comparison with " + g.comparison.id,
        "New warnings · " + (g.comparison.new.join(", ") || "none"),
        ...Object.entries(g.comparison.metrics).map(
          ([k, d]) => "- " + labels[k] + " " + diff(k, d),
        ),
      );
    g.samples.forEach((s, i) =>
      lines.push(
        "### Sample " + (i + 1) + " · " + s.status,
        ...s.notes,
        ...(s.unsupported ?? []).map((k) => "Unsupported " + k),
        ...s.steps.map(
          (t) =>
            "- SCOUT " +
            t.cycle +
            "." +
            t.step +
            " " +
            t.action +
            " " +
            t.status +
            " " +
            fmt("interaction", t.latency),
        ),
        ...(s.network ?? []).map(
          (n) =>
            "- " +
            n.resource +
            " · " +
            fmt("load", n.duration) +
            " · " +
            fmt("transfer", n.bytes),
        ),
      ),
    );
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([md ? lines.join("\n\n") : JSON.stringify(r, null, 2)], {
      type: md ? "text/markdown" : "application/json",
    }),
  );
  a.download = "bolt-" + r.id + (md ? ".md" : ".json");
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function Chart({ points, title }: { points: Point[]; title: string }) {
  if (points.length < 2) return <p>At least two observations needed.</p>;
  const max = Math.max(...points.map((p) => p[1])),
    first = points[0][0],
    span = points.at(-1)![0] - first;
  return (
    <>
      <svg
        role="img"
        aria-label={title + " · peak " + num(max)}
        className="bl-chart"
        viewBox="0 0 600 110"
        preserveAspectRatio="none"
      >
        <polyline
          stroke="currentColor"
          strokeWidth="2"
          vectorEffect="non-scaling-stroke"
          fill="none"
          points={points
            .map(([x, y]) =>
              [
                ((x - first) * 598) / (span || 1) + 1,
                107 - (y * 102) / (max || 1),
              ].join(","),
            )
            .join(" ")}
        />
      </svg>
      <p>
        {title} · {points.length} observations · peak {num(max)}
      </p>
    </>
  );
}
type Bar = [string, number, number, string];
function Bars({ rows }: { rows: Bar[] }) {
  const max = Math.max(...rows.map(([, x, w]) => x + w), 0);
  return (
    <div className="bl-bars">
      {rows.map(([label, x, w, value], i) => (
        <div key={i} title={label + " · " + value}>
          <span>{label}</span>
          <div>
            {max > 0 && (
              <i
                style={{
                  marginLeft: (x / max) * 100 + "%",
                  width: (w / max) * 100 + "%",
                }}
              />
            )}
          </div>
          <code>{value}</code>
        </div>
      ))}
    </div>
  );
}
function Trace({ s }: { s: Sample }) {
  const t = s.timeline,
    m = s.metrics,
    rows = s.network;
  if (!m || !t || !rows) return null;
  const timeline: Bar[] = ["ttfb", "dom", "fcp", "lcp", "load"]
    .filter((k) => k in m)
    .map((k) => [labels[k], 0, m[k], fmt(k, m[k])]);
  for (const [name, items] of [
    ["Task", t.tasks],
    ["Long frame", t.loaf],
    ["Input", t.events],
    ["Shift", t.shifts],
  ] as const)
    for (const [x, y] of items ?? [])
      timeline.push([
        name + " @ " + num(x),
        x,
        name === "Shift" ? 0 : y,
        fmt(name === "Shift" ? "cls" : "load", y),
      ]);
  for (const step of s.steps)
    if (step.latency != null)
      timeline.push([
        step.action + " @ " + num(step.start),
        step.start,
        step.latency,
        fmt("load", step.latency),
      ]);
  return (
    <>
      <div className="bl-split">
        <article className="px-card">
          <h2>Performance timeline</h2>
          <p>From navigation start · ms</p>
          <Bars rows={timeline.sort((a, b) => a[1] - b[1])} />
        </article>
        <article className="px-card">
          <h2>Frame timing</h2>
          <Chart points={t.frames} title="Frame intervals in ms" />
          <p>
            Estimated misses assume 60 Hz. Scroll coverage requires a reviewed
            scroll step and actual movement.
          </p>
          {t.scrolls.length > 0 && (
            <p>
              {t.scrolls.length} scroll events · smooth{" "}
              {fmt("smooth", m.smooth)} · estimated misses{" "}
              {fmt("scrollDrops", m.scrollDrops)}
            </p>
          )}
          <h2>Resource breakdown</h2>
          <Bars
            rows={Array.from(new Set(rows.map((n) => n.kind))).map((k) => {
              const list = rows.filter((r) => r.kind === k),
                total = list.reduce((a, n) => a + (n.bytes ?? 0), 0);
              return [
                k + " × " + list.length,
                0,
                total,
                fmt("transfer", total) +
                  (list.some((n) => n.bytes === null) ? " + unknown" : ""),
              ];
            })}
          />
        </article>
      </div>
      <article className="px-card">
        <h2>Network waterfall</h2>
        <p>Local resource IDs · start + duration in ms · encoded body bytes</p>
        <Bars
          rows={rows.map((n) => [
            n.method +
              " " +
              n.resource +
              (n.cached ? " · hit" : "") +
              (n.blocking ? " · blocking" : ""),
            n.start,
            n.duration,
            num(n.start) +
              " + " +
              num(n.duration) +
              " · " +
              fmt("transfer", n.bytes),
          ])}
        />
      </article>
    </>
  );
}

function Investigation({
  g,
  all,
  compare,
}: {
  g: Group;
  all: Group[];
  compare: (id: string) => void;
}) {
  const [metric, pick] = useState("load"),
    [index, select] = useState(0);
  const stat = g.stats[metric],
    s = g.samples[index],
    past = g.history ?? [],
    delta = g.comparison;
  const trend: Point[] = past
    .slice()
    .reverse()
    .flatMap((h, i) =>
      metric in h.medians ? [[i, h.medians[metric]] as Point] : [],
    );
  if (g.complete && stat?.n === g.samples.length)
    trend.push([past.length, stat.median]);
  return (
    <>
      <article className="px-card">
        <h2>Laboratory medians {g.complete ? "" : "· partial coverage"}</h2>
        <div className="bl-metrics">
          {Object.keys(labels)
            .filter(
              (k) =>
                k in g.stats ||
                [
                  "fcp",
                  "lcp",
                  "cls",
                  "interaction",
                  "api",
                  "load",
                  "ttfb",
                  "transfer",
                ].includes(k),
            )
            .map((k) => (
              <button
                key={k}
                aria-pressed={metric === k}
                onClick={() => pick(k)}
              >
                <span>{labels[k]}</span>
                <strong>{fmt(k, g.stats[k]?.median)}</strong>
                <small>
                  {g.stats[k]
                    ? "n " + g.stats[k].n + " · MAD " + num(g.stats[k].mad)
                    : "Unavailable"}
                </small>
              </button>
            ))}
        </div>
        <p>
          Action to frame includes SCOUT waits. Input event duration comes from
          Event Timing. Neither measures field INP.
        </p>
        <h2>{labels[metric]} · device and cache comparison</h2>
        {stat && (
          <p>
            Range {fmt(metric, stat.low)} – {fmt(metric, stat.high)} · median
            absolute deviation {fmt(metric, stat.mad)} · outliers{" "}
            {stat.n < 3
              ? "need three samples"
              : stat.outliers.join(", ") || "none"}
          </p>
        )}
        <Bars
          rows={all.map((a) => [
            profile(a),
            0,
            a.stats[metric]?.median ?? 0,
            fmt(metric, a.stats[metric]?.median),
          ])}
        />
        <h2>Historical trend</h2>
        {trend.length > 1 ? (
          <>
            <Chart
              points={trend}
              title={
                labels[metric] + " " + unit(metric) + " · oldest to latest"
              }
            />
            <details>
              <summary>Previous observations</summary>
              {past.map((p) => (
                <p key={p.id}>
                  {date(p.started)} · {fmt(metric, p.medians[metric])}
                </p>
              ))}
            </details>
          </>
        ) : (
          <p>No prior compatible series for this metric.</p>
        )}
        {past.length > 0 && (
          <>
            <label>
              Compare against
              <select
                value={delta?.id ?? ""}
                onChange={(e) => compare(e.target.value)}
              >
                <option value="" disabled>
                  Select earlier run
                </option>
                {past.map((h) => (
                  <option key={h.id} value={h.id}>
                    {date(h.started)} · {h.id.slice(0, 8)}
                  </option>
                ))}
              </select>
            </label>
            {delta && (
              <>
                <p>New warnings · {delta.new.join(", ") || "none"}</p>
                {Object.entries(delta.metrics).map(([k, d]) => (
                  <div className="bl-change" key={k}>
                    <span>{labels[k]}</span>
                    <span data-state={d.label}>{diff(k, d)}</span>
                  </div>
                ))}
              </>
            )}
          </>
        )}
      </article>
      <article className="px-card">
        <h2>Explicit budgets</h2>
        {!Object.keys(g.budgets).length && (
          <p>No limits configured for this run.</p>
        )}
        {Object.entries(g.budgets).map(([k, b]) => (
          <div className="bl-change" key={k}>
            <span>
              {labels[k]} · {fmt(k, g.stats[k]?.median)} / limit{" "}
              {fmt(k, b.limit)}
            </span>
            <strong data-state={b.result}>{b.result}</strong>
            {b.advice && (
              <p>
                {b.severity} severity · {b.confidence} confidence in measured
                exceedance · {b.advice}
              </p>
            )}
          </div>
        ))}
        <h2>Bottleneck inspector · {g.warnings.length} warnings</h2>
        <p>Heuristic recommendations ordered by severity and recurrence.</p>
        {g.warnings.map((w, i) => (
          <details className="bl-issue" key={i}>
            <summary>
              <b>{w.severity}</b>
              {w.title} · {w.evidence}
            </summary>
            <p>
              {w.where} · sample {w.samples.join(", ")} · {w.confidence}{" "}
              confidence
            </p>
            <p>{w.cause}.</p>
            <strong>{w.fix}</strong>
            <p>{w.verify}</p>
            <button onClick={() => select(w.samples[0] - 1)}>
              Select evidence sample {w.samples[0]}
            </button>
          </details>
        ))}
        {g.pixel && (
          <p>
            Related PIXEL capture {date(g.pixel.started)} · {g.pixel.count}{" "}
            findings · {g.pixel.categories.join(", ")} · {g.pixel.id}
          </p>
        )}
      </article>
      <div className="px-head">
        <h2>Recorded evidence</h2>
        <select
          aria-label="Evidence sample"
          value={index}
          onChange={(e) => select(Number(e.target.value))}
        >
          {g.samples.map((a, i) => (
            <option value={i} key={i}>
              Sample {i + 1} · {a.status}
            </option>
          ))}
        </select>
      </div>
      {s && (
        <>
          {s.notes.map((n) => (
            <p key={n}>{n}</p>
          ))}
          {!!s.unsupported?.length && (
            <p>Unsupported · {s.unsupported.join(", ")}</p>
          )}
          {s.steps.map((t) => (
            <p key={t.cycle + "." + t.step}>
              SCOUT {t.cycle}.{t.step} · {t.action} · {t.status} ·{" "}
              {fmt("interaction", t.latency)}
            </p>
          ))}
          <Trace s={s} />
        </>
      )}
    </>
  );
}
export default function Results({
  report: r,
  compare,
}: {
  report: Report;
  compare: (id: string) => void;
}) {
  const [group, pick] = useState(0);
  const g = r.groups[group],
    cfg = r.settings;
  return (
    <div>
      <div className="px-head">
        <h2>
          <ChartNoAxesCombined size={19} /> {r.status}
        </h2>
        <button onClick={() => download(r, false)}>
          <Download size={15} />
          JSON
        </button>
        <button onClick={() => download(r, true)}>
          <Download size={15} />
          Markdown
        </button>
      </div>
      <p>
        {r.kind} · {r.browser} · {r.target} · {date(r.started)}
        <br />
        {cfg.samples} planned per profile · {cfg.cpu}× CPU slowdown · +
        {cfg.latency_ms} ms/request · {cfg.cycles} cycles · elapsed{" "}
        {r.duration_ms} ms
      </p>
      {r.error && <p role="alert">{r.error}</p>}
      <div className="px-line">
        {r.groups.map((a, i) => (
          <button key={i} aria-pressed={group === i} onClick={() => pick(i)}>
            {profile(a)}
            {a.complete ? "" : " · incomplete"}
          </button>
        ))}
      </div>
      {g && (
        <Investigation key={group} all={r.groups} g={g} compare={compare} />
      )}
    </div>
  );
}
