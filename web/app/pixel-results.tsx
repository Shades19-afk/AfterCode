import { useState } from "react";
import { ArrowLeft, ArrowRight, Check, Download } from "lucide-react";
import { download } from "./scout-types";

type Issue = {
  id: number;
  code: string;
  category: string;
  severity: string;
  confidence: string;
  classification: string;
  locator: string;
  expected: string;
  observed: string;
  correction: string;
  explanation: string;
  reproduce: string;
  screenshot: string;
};
type View = {
  device: string;
  image?: string;
  issues: Issue[];
  status: string;
  notes: string[];
  tabs: string[];
  manual: string[];
  states: string[];
  versions: { version: number; created: string; run: string }[];
  baseline: number | null;
  diff?: { percent: number | null; changed: number; compared: number };
};
export type Report = {
  id: string;
  url: string;
  started: string;
  views: View[];
  status: string;
  duration_ms: number;
  manual: string[];
  error?: string;
  completed?: number;
  total?: number;
  actions: string[];
  settings: { threshold: number; tolerance: number; ignore: unknown[] };
};
function markdown(r: Report) {
  const safe = (s: string) =>
    s.replace(/[\r\n]/g, " ").replace(/[<>\[\]*_`\\]/g, "\\$&");
  return [
    "# PIXEL",
    safe(r.url),
    r.status + " · " + r.started + " · " + r.duration_ms + " ms",
    r.error,
    "Workflow · " + (r.actions.join(" → ") || "Page load"),
    "Settings · " + safe(JSON.stringify(r.settings)),
    ...r.views.flatMap((v) => [
      "## " + v.device + " · " + v.status,
      ...v.notes,
      v.diff
        ? "Reference v" +
          v.baseline +
          " · " +
          v.diff.changed +
          " of " +
          v.diff.compared +
          " pixels changed"
        : "No comparison",
      ...v.issues.flatMap((i) => [
        "### " + i.expected,
        i.classification +
          " · " +
          i.category +
          " · " +
          i.severity +
          " severity · " +
          i.confidence +
          " confidence",
        safe(i.locator),
        safe(i.observed),
        i.explanation,
        i.correction,
        safe(i.reproduce),
        "[Highlighted capture](" + location.origin + i.screenshot + ")",
      ]),
      "### Manual review",
      ...[...v.states, ...v.manual].map(safe),
      "Tab order · " + safe(v.tabs.join(" → ")),
    ]),
    ...r.manual,
  ].join("\n\n");
}
function Compare({ v, issue }: { v: View; issue?: Issue }) {
  const [mode, set] = useState("Issues"),
    [split, slide] = useState(50),
    [version, pick] = useState<number>();
  const current = v.image + "/current",
    ref = version ?? v.baseline ?? v.versions[0]?.version;
  const before = v.image + "/v" + ref;
  const [width, height] = v.device.split("x").map(Number);
  const choices = [
    "Issues",
    "Current",
    ...(ref ? ["Side by side", "Slider"] : []),
    ...(v.diff ? ["Pixel diff"] : []),
  ];
  return (
    <div className="px-view">
      <div className="px-tools">
        {choices.map((m) => (
          <button key={m} aria-pressed={mode === m} onClick={() => set(m)}>
            {m}
          </button>
        ))}
      </div>
      {mode === "Side by side" ? (
        <div className="px-pair">
          <div>
            Reference v{ref}
            <img src={before} alt="Approved baseline" />
          </div>
          <div>
            Current
            <img src={current} alt="Current render" />
          </div>
        </div>
      ) : mode === "Slider" ? (
        <>
          <div
            className="px-split"
            style={{ maxWidth: (620 * width) / height, margin: "auto" }}
          >
            <img src={current} alt="Current render" />
            <img
              src={before}
              style={{ clipPath: "inset(0 " + (100 - split) + "% 0 0)" }}
              alt="Approved baseline"
            />
            <span style={{ left: split + "%" }} />
            <input
              type="range"
              aria-label="Before and after"
              value={split}
              onChange={(e) => slide(+e.target.value)}
            />
          </div>
          <p>
            Reference v{ref} on left · Current on right · {split}%
          </p>
        </>
      ) : (
        <a
          className="px-shot"
          href={
            mode === "Issues" && issue
              ? issue.screenshot
              : mode === "Pixel diff"
                ? v.image + "/diff"
                : current
          }
          target="_blank"
          rel="noreferrer"
        >
          <img
            src={
              mode === "Issues" && issue
                ? issue.screenshot
                : mode === "Pixel diff"
                  ? v.image + "/diff"
                  : current
            }
            alt={
              mode === "Issues" && issue
                ? "Highlighted " + issue.locator
                : mode + " screenshot"
            }
          />
        </a>
      )}
      {v.versions.length > 0 && (
        <label>
          Comparison reference
          <select
            value={ref}
            onChange={(e) => {
              pick(+e.target.value);
              set("Side by side");
            }}
          >
            {v.versions.map((x) => (
              <option key={x.version} value={x.version}>
                v{x.version} · {new Date(x.created).toLocaleString()}
              </option>
            ))}
          </select>
        </label>
      )}
      {v.diff ? (
        <p>
          Measured against v{v.baseline} · {v.diff.changed.toLocaleString()} /{" "}
          {v.diff.compared.toLocaleString()} pixels changed ·{" "}
          {v.diff.percent === null ? "No comparison" : v.diff.percent + "%"}
        </p>
      ) : (
        <p>No reference was available at capture time.</p>
      )}
    </div>
  );
}
function Panel({
  v,
  r,
  approve,
}: {
  v: View;
  r: Report;
  approve: (d: string) => void;
}) {
  const [filter, choose] = useState("All"),
    [pos, select] = useState(0);
  const items = v.issues.filter(
    (i) =>
      filter === "All" ||
      [i.category, i.severity, i.classification].includes(filter),
  );
  const i = items[pos],
    saved = v.versions.some((x) => x.run === r.id);
  return (
    <>
      {v.notes.map((n, k) => (
        <p key={k} role="alert">
          {n}
        </p>
      ))}
      <div className="px-panel">
        {v.image ? (
          <Compare v={v} issue={i} />
        ) : (
          <div className="empty">Capture unavailable</div>
        )}
        <div className="px-detail">
          <div className="px-tools">
            <select
              aria-label="Filter findings"
              value={filter}
              onChange={(e) => {
                choose(e.target.value);
                select(0);
              }}
            >
              {[
                "All",
                "Confirmed",
                "Warning",
                "High",
                "Medium",
                "Responsive",
                "Accessibility",
                "Visual",
                "Interaction",
              ].map((f) => (
                <option key={f}>{f}</option>
              ))}
            </select>
            <button
              aria-label="Previous finding"
              disabled={!pos}
              onClick={() => select(pos - 1)}
            >
              <ArrowLeft size={14} />
            </button>
            <span>
              {items.length ? pos + 1 : 0} / {items.length}
            </span>
            <button
              aria-label="Next finding"
              disabled={pos >= items.length - 1}
              onClick={() => select(pos + 1)}
            >
              <ArrowRight size={14} />
            </button>
          </div>
          {i ? (
            <div aria-live="polite">
              <select
                aria-label="Select finding"
                value={pos}
                onChange={(e) => select(+e.target.value)}
              >
                {items.map((x, k) => (
                  <option value={k} key={k}>
                    {k + 1}. {x.code} · {x.locator}
                  </option>
                ))}
              </select>
              <h4>
                {i.classification} · {i.category} · {i.severity} severity
              </h4>
              <h2>{i.expected}</h2>
              <code>{i.locator}</code>
              <p className="px-measure">{i.observed}</p>
              <b>Likely explanation · {i.confidence} confidence</b>
              <p>{i.explanation}</p>
              <b>Suggested correction</b>
              <p>{i.correction}</p>
              <b>Reproduce</b>
              <p>{i.reproduce}</p>
            </div>
          ) : (
            <p>
              {v.status === "Complete"
                ? "No matching automated findings. Check manual review."
                : "Audit incomplete. Check the capture notes."}
            </p>
          )}
          <details>
            <summary>Manual review &amp; observed states</summary>
            {[...v.states, ...v.manual, ...r.manual].map((s, k) => (
              <p key={k}>{s}</p>
            ))}
            <p>Tab order · {v.tabs.join(" → ") || "Unavailable"}</p>
          </details>
          <button
            disabled={saved || v.status !== "Complete"}
            onClick={() => approve(v.device)}
          >
            <Check size={15} />
            {saved ? "Approved reference" : "Approve " + v.device + " baseline"}
          </button>
        </div>
      </div>
    </>
  );
}
export default function Results({
  report: r,
  approve,
}: {
  report: Report;
  approve: (d: string) => void;
}) {
  const [pos, select] = useState(0),
    v = r.views[pos],
    all = r.views.flatMap((x) => x.issues),
    count = all.filter((i) => i.classification === "Confirmed").length;
  return (
    <div className="px-card">
      <div className="px-tools">
        <h2>
          {r.status} · {(r.duration_ms / 1000).toFixed(1)}s
        </h2>
        <button onClick={() => download("pixel-" + r.id, r)}>
          <Download size={14} />
          JSON
        </button>
        <button onClick={() => download("pixel-" + r.id, markdown(r))}>
          Markdown
        </button>
      </div>
      <code>{r.url}</code>
      <p>
        {count} confirmed · {all.length - count} warnings ·{" "}
        {r.settings.threshold}% budget · RGB tolerance {r.settings.tolerance} ·{" "}
        {r.settings.ignore.length} ignored regions
      </p>
      {r.error && <p role="alert">{r.error}</p>}
      <div className="px-grid">
        {r.views.map((x, n) => (
          <button
            key={x.device}
            aria-pressed={pos === n}
            onClick={() => select(n)}
          >
            {x.image && <img src={x.image + "/current"} alt="" />}
            <strong>{x.device}</strong>
            <small>
              {x.status === "Complete"
                ? x.issues.length + " findings"
                : "Incomplete"}
            </small>
          </button>
        ))}
      </div>
      {v && <Panel v={v} key={v.device} r={r} approve={approve} />}
    </div>
  );
}
