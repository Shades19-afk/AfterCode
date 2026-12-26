import { useState } from "react";
import { useEvaluation } from "./evaluation";
import { ArrowRight, ChevronRight, Waypoints } from "lucide-react";
import type { Plan, Result } from "./tesla-types";
import { base, time } from "./scout-types";

export function Graph({ p, filter }: { p: Plan; filter: (v: string) => void }) {
  const [page, pick] = useState(0);
  const view = p.pages[page] ?? p.pages[0],
    c = p.coverage;
  if (!view)
    return (
      <p>
        No readable page discovered. Check the target and baseline evidence.
      </p>
    );
  const tested = new Set(c.untested);
  const eligible = new Set(p.cases.flatMap((x) => x.elements));
  return (
    <>
      <div className="counts">
        {[
          ["Pages", p.pages.length],
          ["Discovered", c.discovered],
          ["Interacted", c.tested + "/" + c.eligible],
          ["Verified", c.verified],
          ["Untested", c.untested.length],
          ["Not run", c.skipped],
          ["Needs input", c.review],
          ["Confirmed", c.confirmed],
        ].map(([name, n]) => (
          <div key={name}>
            {name}
            <strong>{n}</strong>
          </div>
        ))}
      </div>
      <p>
        Interaction coverage counts eligible discovered controls reached by
        tests. It does not measure source coverage. Confirmed counts affected
        workflows, which may share a cause.
      </p>
      <details className="map" open>
        <summary>
          <Waypoints size={17} />
          Interface graph · {p.pages.length}{" "}
          {p.pages.length === 1 ? "page" : "pages"}
        </summary>
        <div className="paths">
          {p.pages.map((v, i) => (
            <button
              key={v.url}
              aria-pressed={i === page}
              onClick={() => {
                pick(i);
                filter("");
              }}
            >
              P{i + 1} · {new URL(v.url).pathname}
            </button>
          ))}
        </div>
        <p>
          {view.url} · {view.forms} forms · {view.controls.length} controls{" "}
          {view.truncated && "· truncated"}
        </p>
        {view.signals.map((s, i) => (
          <small key={i}>
            {s.kind} · {s.visible ? "visible" : "hidden"}　
          </small>
        ))}
        {view.warnings.map((warning, i) => (
          <p key={i} className="warning">
            Heuristic · {warning}
          </p>
        ))}
        <div className="nodes">
          {view.controls.map((e) => {
            const to = p.pages.findIndex((v) => v.url === e.href);
            const observed = p.cases.filter(
              (c) => c.elements.includes(e.id) && p.results[c.id],
            );
            return (
              <div key={e.id}>
                <button
                  disabled={!eligible.has(e.id)}
                  onClick={() => filter(e.id)}
                  title={e.reason || "Filter workflows"}
                >
                  <code>{e.id}</code>
                  <ChevronRight size={13} />
                  <span>
                    {e.name || "No safe name"}
                    <code>
                      {e.type || e.role} {e.mobile_only && "· mobile only"}{" "}
                      {e.required && "· required"} {e.min && "min " + e.min}{" "}
                      {e.max && "max " + e.max} {e.pattern && "· pattern"}{" "}
                      {e.minlength > 0 && "min length " + e.minlength}{" "}
                      {e.maxlength >= 0 && "max length " + e.maxlength}
                    </code>
                    {observed.map((c) => (
                      <code key={c.id}>
                        {c.kind} → {p.results[c.id].classification}
                      </code>
                    ))}
                  </span>
                  <small>
                    {e.reason ||
                      (tested.has(e.id)
                        ? "untested"
                        : eligible.has(e.id)
                          ? "tested"
                          : "unplanned")}
                  </small>
                </button>
                {e.href && (
                  <button
                    onClick={() => {
                      pick(to);
                      filter("");
                    }}
                    disabled={to < 0}
                  >
                    <ArrowRight size={14} />
                    {to >= 0 ? "P" + (to + 1) : new URL(e.href).pathname}
                  </button>
                )}
              </div>
            );
          })}
        </div>
      </details>
    </>
  );
}

export function Outcome({ result: r }: { result: Result }) {
  return (
    <div className="outcome">
      <section>
        <b className={r.classification}>{r.classification}</b>
        <small>
          {r.source} · {r.step}
        </small>
      </section>
      <p>{r.message}</p>
      <p>Expected · {r.expected}</p>
      {r.attempts.length > 1 && (
        <h3>
          {r.consistency} · {r.attempts.length - 1} repeats
        </h3>
      )}
      {r.attempts.map((a, i) => (
        <details key={a.run}>
          <summary>
            {i ? "Repeat " + i : "Initial run"} · {a.status} ·{" "}
            {time(a.duration)}
          </summary>
          {i > 0 && <p>{a.message}</p>}
          {a.signals.map((s, j) => (
            <code key={j}>{s}</code>
          ))}
          {a.observed.map((s, j) => (
            <code key={"s" + j}>
              {s.action} → {s.url} · {s.status}
            </code>
          ))}
          <section>
            {a.screenshot && (
              <a
                href={base + "/runs/" + a.run + "/files/" + a.screenshot}
                download
              >
                Screenshot
              </a>
            )}
            <a
              href={base + "/runs/" + a.run}
              download={"scout-" + a.run + ".json"}
            >
              Evidence JSON
            </a>
          </section>
        </details>
      ))}
    </div>
  );
}

export function Insights({ p }: { p: Plan }) {
  const evaluation = useEvaluation(p);
  const ranking = ["confirmed", "suspicious", "insufficient", "verified"];
  const sorted = p.cases
    .filter((c) => p.results[c.id])
    .sort(
      (a, b) =>
        ranking.indexOf(p.results[a.id].classification) -
        ranking.indexOf(p.results[b.id].classification),
    );
  return (
    <>
      {evaluation.summary}
      {sorted.map((c) => (
        <details className="proposal" key={c.id}>
          <summary>
            <b className={p.results[c.id].classification}>
              {p.results[c.id].classification}
            </b>
            <span>{c.purpose}</span>
          </summary>
          <Outcome result={p.results[c.id]} />
          {evaluation.review(p.results[c.id].run)}
        </details>
      ))}
      <h2>Discovery evidence</h2>
      {p.baselines.map((b) => (
        <details className="proposal" key={b.run}>
          <summary>
            <b className={b.status}>{b.status}</b>
            <span>{b.url}</span>
          </summary>
          {b.issues.map((issue, i) => (
            <div key={i}>
              <p>{issue}</p>
              {evaluation.baseline(b.run, i)}
            </div>
          ))}
          <a
            href={base + "/runs/" + b.run}
            download={"baseline-" + b.run + ".json"}
          >
            SCOUT report
          </a>
        </details>
      ))}
      {p.pages.map((v, j) =>
        v.warnings.map((warning, i) => (
          <div className="proposal" key={j + "-" + i}>
            <p>
              {v.url} · {warning}
            </p>
            {evaluation.review("page-" + j + "-" + i)}
          </div>
        )),
      )}
    </>
  );
}
