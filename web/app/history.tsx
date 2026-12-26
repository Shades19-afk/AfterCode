"use client";
import { useState, useEffect } from "react";

type Run = {
  id: number;
  finished_at: string;
  warnings: number;
  partial: boolean;
};
type Change = {
  agent: string;
  check: string;
  location: string;
  detail: string;
};
const groups = ["new", "persistent", "resolved", "unverified"] as const;
type Changes = Record<(typeof groups)[number], Change[]>;

function Load<T>({
  url,
  children,
}: {
  url: string;
  children: (data: T) => React.ReactNode;
}) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    fetch(url, { signal: controller.signal, cache: "no-store" })
      .then(async (res) => {
        if (!res.ok)
          throw Error("Could not load scan history. Refresh to retry.");
        setData(await res.json());
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(String(e));
      });
    return () => controller.abort();
  }, [url]);
  if (error) return <p role="alert">{error}</p>;
  return data ? children(data) : <p role="status">Loading scan history…</p>;
}

export default function History({ project }: { project: number }) {
  const base = "/api/projects/" + project;
  const [from, setFrom] = useState<number>();
  const [to, setTo] = useState<number>();
  return (
    <Load<Run[]> url={base + "/runs"}>
      {(runs) => {
        if (!runs.length) return null;
        const before = from ?? runs[1]?.id,
          after = to ?? runs[0].id;
        const options = runs.map((run) => (
          <option key={run.id} value={run.id}>
            #{run.id} · {new Date(run.finished_at).toLocaleString()} ·{" "}
            {run.warnings} warnings{run.partial ? " · Partial" : ""}
          </option>
        ));
        const url = base + "/compare?before=" + before + "&after=" + after;
        return (
          <div className="history log">
            <section>
              <h2>Scan history</h2>
              <small>
                {runs.length} {runs.length === 1 ? "run" : "runs"}
              </small>
            </section>
            {runs.length === 1 ? (
              <p>
                Run #{after}
                {runs[0].partial ? " · Partial" : ""} · Inspect again to compare
                warnings.
              </p>
            ) : (
              <>
                <div className="selectors">
                  <label>
                    Baseline
                    <select
                      value={before}
                      onChange={(e) => {
                        const id = Number(e.target.value);
                        setFrom(id);
                        if (id >= after) setTo(undefined);
                      }}
                    >
                      {options.slice(1)}
                    </select>
                  </label>
                  <label>
                    Compare with
                    <select
                      value={after}
                      onChange={(e) => setTo(Number(e.target.value))}
                    >
                      {options.slice(
                        0,
                        runs.findIndex((r) => r.id === before),
                      )}
                    </select>
                  </label>
                </div>
                {after <= before ? (
                  <p role="alert">Choose a later comparison run.</p>
                ) : (
                  <Load<Changes> key={url} url={url}>
                    {(changes) => (
                      <div aria-live="polite">
                        {runs.some(
                          (r) =>
                            r.partial && (r.id === after || r.id === before),
                        ) && (
                          <p className="warn">
                            Partial coverage. New means absent from the
                            baseline. Missing warnings require a complete
                            follow-up scan.
                          </p>
                        )}
                        {groups.map((group) => {
                          const items = changes[group];
                          if (group === "unverified" && !items.length)
                            return null;
                          return (
                            <details key={group}>
                              <summary>
                                <b
                                  className={
                                    group === "new"
                                      ? "warn"
                                      : group === "resolved" && items.length
                                        ? "pass"
                                        : ""
                                  }
                                >
                                  {group}
                                </b>
                                {items.length}{" "}
                                {items.length === 1 ? "warning" : "warnings"}
                              </summary>
                              {items.length === 0 && (
                                <p>No {group} warnings.</p>
                              )}
                              {items.map((item, i) => (
                                <p key={i}>
                                  {item.agent} · {item.check}
                                  <code>{item.location}</code>
                                  {item.detail}
                                </p>
                              ))}
                            </details>
                          );
                        })}
                      </div>
                    )}
                  </Load>
                )}
              </>
            )}
          </div>
        );
      }}
    </Load>
  );
}
