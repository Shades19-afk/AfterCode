"use client";
import { useEffect, useState } from "react";
import { type Definition, type Run, request, download } from "./scout-types";
import Results from "./scout-report";
import "./nexus.css";

const rules: Record<string, string> = {
  count_delta: "Counter change",
  subtotal: "Quantity × unit price",
  persist: "Saved after refresh",
  filter: "Exact filter",
  sort: "Sort order",
  reset: "Restore membership",
  create: "One record added",
  update: "Record value changed",
  delete: "One record removed",
  api_ui: "API matches table",
  eventually: "Text appears by deadline",
};
type Rule = Record<string, string | number | boolean>;
const initial = { check: "count_delta", target: "", delta: 1 };
function fieldKey(d: Definition) {
  return "aftercode.nexus.v1." + d.project_id + "." + d.id;
}
const ints = ["baseline", "id_column", "column", "delta", "deadline_ms"];
const active = (status: string) =>
  ["queued", "running", "paused"].includes(status);
export default function Nexus() {
  const [library, setLibrary] = useState<Definition[]>([]),
    [selected, pick] = useState<Definition>(),
    [rule, set] = useState<Rule>(initial),
    [message, say] = useState(""),
    [busy, lock] = useState(false),
    [run, show] = useState<Run>(),
    [key, watch] = useState("");
  const check = String(rule.check),
    table = !["count_delta", "subtotal", "eventually"].includes(check);
  const steps = selected?.scenario.steps ?? [];
  function choose(d: Definition) {
    pick(d);
    show(undefined);
    say("");
    set(initial);
    try {
      const saved = JSON.parse(localStorage.getItem(fieldKey(d)) ?? "null");
      if (saved && saved.scenario === JSON.stringify(d.scenario)) {
        set(saved.rule);
        say("Restored this scenario’s saved rule.");
      }
    } catch {
      say("Could not load a saved rule.");
    }
  }
  useEffect(() => {
    request<Definition[]>("/library")
      .then((list) => {
        setLibrary(list);
        if (list.length) choose(list[0]);
      })
      .catch((e) => say(String(e)));
  }, []);
  useEffect(() => {
    if (!key) return;
    let cancelled = false,
      timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const data = await request<Run>("/runs/" + key);
        if (cancelled) return;
        show(data);
        if (active(data.status)) timer = setTimeout(poll, 500);
        else {
          lock(false);
          watch("");
        }
      } catch (e) {
        if (!cancelled) {
          say(String(e));
          lock(false);
          watch("");
        }
      }
    }
    poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [key]);
  function change(k: string, v: unknown) {
    set((prev) => ({ ...prev, [k]: v as string | number | boolean }));
    say("");
  }
  function input(k: string, title: string, placeholder = "", fallback = "") {
    return (
      <label>
        {title}
        <input
          value={String(rule[k] ?? fallback)}
          placeholder={placeholder}
          type={ints.includes(k) ? "number" : "text"}
          onChange={(e) =>
            change(
              k,
              ints.includes(k) && e.target.value
                ? Number(e.target.value)
                : e.target.value,
            )
          }
        />
      </label>
    );
  }
  function menu(k: string, title: string, options: Record<string, string>) {
    return (
      <label>
        {title}
        <select
          value={String(rule[k] ?? Object.keys(options)[0])}
          onChange={(e) =>
            change(
              k,
              k === "baseline" ? Number(e.target.value) : e.target.value,
            )
          }
        >
          {Object.entries(options).map(([i, v]) => (
            <option key={i} value={i}>
              {v}
            </option>
          ))}
        </select>
      </label>
    );
  }
  async function start() {
    if (!selected || busy) return;
    if (
      !window.confirm(
        "Run these reviewed steps on " +
          selected.scenario.url +
          "? Use only authorised disposable data. Confirm that both snapshots will be complete and ready.",
      )
    )
      return;
    lock(true);
    show(undefined);
    say("");
    try {
      const response = await fetch("/api/nexus/runs", {
        method: "POST",
        headers: { "X-Aftercode": "local", "Content-Type": "application/json" },
        body: JSON.stringify({
          scenario: selected.scenario,
          project_id: selected.project_id,
          rule,
          approved: true,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw Error(data.detail);
      watch(data.id);
    } catch (e) {
      say(String(e));
      lock(false);
    }
  }
  return (
    <main className="scout nexus">
      <aside>
        <h4>NEXUS / WORKFLOWS</h4>
        {library.map((d) => (
          <button
            key={d.id}
            disabled={busy}
            className={selected?.id === d.id ? "active" : ""}
            onClick={() => choose(d)}
          >
            {d.scenario.name}
          </button>
        ))}
        <p>
          Save a scenario from Auto Test or the Test Library. Rules stay in this
          browser for the selected scenario.
        </p>
      </aside>
      <article>
        <h1>Verify an outcome</h1>
        {selected ? (
          <>
            <p>{selected.scenario.url}</p>
            <ol>
              {steps.map((s, i) => (
                <li key={i}>
                  {[s.action, s.target, s.value].filter(Boolean).join(" · ")}
                </li>
              ))}
            </ol>
            <fieldset disabled={busy}>
              <legend>Expected behaviour</legend>
              <div className="fields">
                <label>
                  Check
                  <select
                    value={check}
                    onChange={(e) => {
                      set({ check: e.target.value, target: "" });
                      say("");
                    }}
                  >
                    {Object.entries(rules).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                </label>
                {input(
                  "target",
                  table ? "Table ID" : "Result element ID",
                  "id or data-testid",
                )}
                {!["api_ui", "subtotal", "eventually"].includes(check) &&
                  menu(
                    "baseline",
                    "Before snapshot",
                    Object.fromEntries(
                      steps.map((_, i) => [
                        i,
                        i ? "After step " + i : "Page load",
                      ]),
                    ),
                  )}
              </div>
              {table && (
                <>
                  <p>
                    Use a complete HTML table. Count columns from 1. Include a
                    wait step if results load asynchronously.
                  </p>
                  <div className="fields">
                    {input("id_column", "Record ID column", "", "1")}
                    {input("column", "Value column", "", "2")}
                  </div>
                </>
              )}
              <div className="fields">
                {check === "count_delta" &&
                  input("delta", "Expected change", "", "1")}
                {check === "subtotal" && (
                  <>
                    {input("quantity", "Quantity element ID")}
                    {input("unit_price", "Unit price element ID")}
                    {input("tolerance", "Tolerance", "", "0")}
                  </>
                )}
                {["create", "delete", "update", "persist"].includes(check) &&
                  input("record", "Record ID")}
                {["filter", "update", "eventually"].includes(check) &&
                  input("value", "Expected text")}
                {check === "eventually" &&
                  input(
                    "deadline_ms",
                    "Deadline after last step (ms)",
                    "",
                    "2000",
                  )}
                {check === "sort" && (
                  <>
                    {menu("direction", "Order", {
                      asc: "Ascending",
                      desc: "Descending",
                    })}
                    {menu("kind", "Values", {
                      number: "Numbers",
                      text: "Text",
                    })}
                  </>
                )}
                {check === "api_ui" && (
                  <>
                    {input("endpoint", "Observed JSON path", "/inventory")}
                    {input("field", "Field in each row", "amount")}
                  </>
                )}
              </div>
              {check === "persist" && (
                <p>
                  Choose the snapshot immediately before refresh. Only wait
                  steps may follow refresh.
                </p>
              )}
              {steps.some((s) => s.action === "double") && (
                <label className="toggle">
                  <input
                    type="checkbox"
                    checked={rule.split_double === true}
                    onChange={(e) => change("split_double", e.target.checked)}
                  />
                  Use two separately targeted clicks
                </label>
              )}
              <p>
                Only use synthetic data. Review all steps and values before
                running.
              </p>
              <section>
                <button className="primary" onClick={start}>
                  Approve & run
                </button>
                <button
                  onClick={() => {
                    try {
                      localStorage.setItem(
                        fieldKey(selected),
                        JSON.stringify({
                          scenario: JSON.stringify(selected.scenario),
                          rule,
                        }),
                      );
                      say("Rule saved in this browser.");
                    } catch {
                      say("Storage unavailable.");
                    }
                  }}
                >
                  Save rule
                </button>
                <button onClick={() => download("nexus-rule", rule)}>
                  Export JSON
                </button>
                <label className="import">
                  Import rule
                  <input
                    type="file"
                    accept=".json"
                    onChange={async (e) => {
                      const f = e.target.files?.[0];
                      if (!f) return;
                      try {
                        if (f.size > 4096) throw Error();
                        const obj = JSON.parse(await f.text());
                        if (
                          typeof obj?.check !== "string" ||
                          !Object.prototype.hasOwnProperty.call(
                            rules,
                            obj.check,
                          ) ||
                          Object.values(obj).some(
                            (v) =>
                              !["number", "string", "boolean"].includes(
                                typeof v,
                              ),
                          )
                        )
                          throw Error();
                        set(obj);
                        say("Review imported rule before execution.");
                      } catch {
                        say("Invalid rule file.");
                      } finally {
                        e.target.value = "";
                      }
                    }}
                  />
                </label>
              </section>
            </fieldset>
          </>
        ) : (
          <div className="empty">
            Choose a workflow from the Test Library to add a business rule.
          </div>
        )}
        <p role="status">{busy ? "Executing on desktop…" : message}</p>
        {busy && key && (
          <button
            onClick={() =>
              request("/runs/" + key + "/stop", {}).catch((e) => say(String(e)))
            }
          >
            Stop run
          </button>
        )}
        {run && (
          <>
            <h2>{run.status.toUpperCase()}</h2>
            <p>
              {run.message ||
                (!busy
                  ? "Workflow stopped before the rule could be verified."
                  : "")}
            </p>
            <Results
              r={run}
              history={[]}
              busy={busy}
              onRemove={() =>
                request<Run>("/runs/" + run.id + "/remove", {})
                  .then(show)
                  .catch((e) => say(String(e)))
              }
            />
          </>
        )}
      </article>
    </main>
  );
}
