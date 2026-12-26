import { useState } from "react";
import { Monitor, ArrowDownToLine, Trash2 } from "lucide-react";
import {
  type Run,
  type Summary,
  download,
  time,
  base,
  request,
} from "./scout-types";

function markdown(r: Run) {
  const rows = [
    "# SCOUT · " + r.status,
    r.started_at + " · " + time(r.duration_ms) + " · " + r.config.browser,
    "    " + r.config.url,
    "## Reproduction",
  ];
  for (const s of r.steps) {
    rows.push(
      "### " + s.id + " · " + s.status,
      "    " +
        [s.expected, s.locator, s.actual, s.url, s.at, s.screenshot].join(
          " | ",
        ),
    );
  }
  rows.push(
    "## Events",
    ...r.events.map(
      (e) => "    " + [e.at, e.step, e.kind, e.message].join(" · "),
    ),
    "## Evidence",
    ...r.artifacts.map((a) => "- " + a),
  );
  return rows.join("\n\n");
}
export default function Results({
  r,
  history,
  onRemove,
  busy,
}: {
  r: Run;
  history: Summary[];
  onRemove: () => void;
  busy: boolean;
}) {
  const [previous, compare] = useState<Run>(),
    [error, setError] = useState("");
  const root = base + "/runs/" + r.id + "/files/";
  const active = r.steps.find((s) => s.status === "running");
  const jpg = r.artifacts.filter((f) => f.endsWith(".jpg"));
  const current = r.frame
    ? root + "preview?v=" + r.frame
    : jpg.length
      ? root + jpg[jpg.length - 1]
      : "";
  const name = r.config.scenario?.name ?? "Page baseline";
  const finished = !["running", "paused", "queued"].includes(r.status);
  return (
    <>
      <div className="screen">
        <section>
          <i className={r.status} />
          <small>
            {r.config.browser} · {active?.viewport ?? r.config.viewport}
          </small>
          <code>{r.config.url}</code>
        </section>
        {current ? (
          <img alt="Latest captured browser frame" src={current} />
        ) : (
          <div className="standby">
            <Monitor size={32} />
            <p>
              {finished
                ? "Preview unavailable"
                : r.status === "queued"
                  ? "Waiting for a browser"
                  : "Awaiting a captured frame"}
            </p>
          </div>
        )}
        <section aria-live="polite">
          <b className={r.status}>{r.status}</b>
          <span>{active ? active.expected + " " + active.locator : name}</span>
          <small>{time(r.duration_ms)}</small>
        </section>
      </div>
      {r.message && <p role="status">{r.message}</p>}
      <div className="counts">
        {[
          "passed",
          "failed",
          "skipped",
          "pending",
          "warning",
          "error",
          "inconclusive",
        ].map((status, i) => {
          const count = r.steps.filter((s) => s.status === status).length;
          return (
            (i < 4 || count > 0) && (
              <div key={status}>
                {status}
                <strong className={status}>{count}</strong>
              </div>
            )
          );
        })}
      </div>
      <section>
        <h2>Execution timeline</h2>
        {finished && (
          <>
            <button onClick={() => download("scout-" + r.id, r)}>
              <ArrowDownToLine size={14} />
              JSON
            </button>
            <button onClick={() => download("scout-" + r.id, markdown(r))}>
              Markdown
            </button>
          </>
        )}
      </section>
      {finished && (
        <label>
          Compare with
          <select
            value={previous?.id ?? ""}
            onChange={async (e) => {
              setError("");
              const id = e.target.value;
              try {
                compare(id ? await request<Run>("/runs/" + id) : undefined);
              } catch (e) {
                setError(String(e));
              }
            }}
          >
            <option value="">Choose another execution</option>
            {history
              .filter((h) => h.id !== r.id && h.name === name)
              .map((h) => (
                <option value={h.id} key={h.id}>
                  {h.status} · {new Date(h.started_at).toLocaleString()} ·{" "}
                  {h.id.slice(0, 6)}
                </option>
              ))}
          </select>
        </label>
      )}
      {error && <p role="alert">{error}</p>}
      {previous && (
        <p>
          Previous · {previous.config.url} · {previous.status} ·{" "}
          {time(previous.duration_ms)}. Only matching steps are compared.
        </p>
      )}
      <div className="log">
        {r.steps.map((s, i) => {
          const old = previous?.steps.find(
            (v) =>
              v.id === s.id &&
              v.action === s.action &&
              v.locator === s.locator &&
              (s.action === "load" || v.expected === s.expected),
          );
          return (
            <details
              key={s.id}
              open={s.status === "failed" || s.status === "error"}
            >
              <summary>
                <b className={s.status}>{s.status}</b>
                <span>
                  {s.expected}
                  <code>
                    {s.id}　{s.locator}
                  </code>
                </span>
                <small>
                  {previous
                    ? "prior " + (old?.status ?? "—")
                    : s.duration_ms
                      ? time(s.duration_ms)
                      : ""}
                </small>
              </summary>
              <p>
                {s.actual || "No result yet"} ·{" "}
                {s.at && new Date(s.at).toLocaleTimeString()}
                <code>{s.url}</code>
              </p>
              {s.screenshot && (
                <a href={root + s.screenshot} download>
                  Download screenshot
                </a>
              )}
              {s.status === "failed" && (
                <p>
                  Reproduce by opening {r.config.url} at {s.viewport} size and
                  repeating the {s.viewport} steps through {s.id}.
                </p>
              )}
            </details>
          );
        })}
      </div>
      <section>
        <h2>Console & network · {r.events.length}</h2>
      </section>
      <div className="terminal" tabIndex={0}>
        {r.events.length ? (
          r.events.map((e, i) => (
            <code key={i}>
              <span>{e.step}</span>
              <span>
                {e.kind} · {e.message}
              </span>
            </code>
          ))
        ) : (
          <p>No events recorded.</p>
        )}
      </div>
      {r.artifacts.length > 0 && (
        <>
          <section>
            <h2>Evidence</h2>
            {finished && (
              <button
                disabled={busy}
                onClick={() => {
                  if (
                    confirm(
                      "Delete saved screenshots, traces and video for this run?",
                    )
                  )
                    onRemove();
                }}
              >
                <Trash2 size={15} />
                Delete artifacts
              </button>
            )}
          </section>
          <div className="gallery">
            {r.artifacts.map((file) => (
              <a href={root + file} download key={file}>
                {file.endsWith(".jpg") && (
                  <img loading="lazy" src={root + file} alt={file} />
                )}{" "}
                {file}
              </a>
            ))}
          </div>
        </>
      )}
    </>
  );
}
