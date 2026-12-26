"use client";
import { useEffect, useState, useRef } from "react";
import { Play, Compass, Square, Pause, Save } from "lucide-react";
import {
  type Choice,
  type Proposal,
  type Plan,
  profiles,
  settings,
  api,
  saveText,
} from "./tesla-types";
import { Graph, Insights, Outcome } from "./tesla-insights";
import { type Scenario, request, download, time } from "./scout-types";
import "./tesla.css";

function Review({
  item,
  choice,
  selected,
  update,
  check,
  plan,
}: {
  item: Proposal;
  choice: Choice;
  selected: boolean;
  update: (c: Choice) => void;
  check: (v: boolean) => void;
  plan: Plan;
}) {
  const [notice, say] = useState("");
  const need = item.review && !choice.expected.trim();
  async function output(format: string) {
    try {
      const result = await api<{
        scenario: Scenario;
        typescript: string;
        markdown: string;
      }>(plan.id + "/export", choice);
      const name = "tesla-" + item.id;
      if (format === "library") {
        await request("/library", {
          scenario: result.scenario,
          project_id: null,
        });
        say("Saved in Test Library");
      } else if (format === "json") download(name, result.scenario);
      else if (format === "ts") saveText(name + ".spec.ts", result.typescript);
      else saveText(name + ".md", result.markdown);
    } catch (e) {
      say(String(e));
    }
  }
  return (
    <div className="proposal">
      <details>
        <summary>
          <span>
            <small>
              {item.id}　{item.profile} · {item.confidence} confidence
            </small>
            <br />
            {item.purpose}
          </span>
          <b className={need ? "warning" : choice.expected ? "passed" : ""}>
            {need
              ? "needs input"
              : choice.expected
                ? "defined"
                : item.heuristic
                  ? "heuristic"
                  : "inferred"}
          </b>
        </summary>
        <p>
          {item.preconditions} {item.rationale}
        </p>
        <code>{item.scenario.url}</code>
        <ol>
          {item.scenario.steps.map((s, i) => (
            <li key={i}>
              {s.action.replace("_", " ")} {s.target && "· " + s.target}{" "}
              <em>{s.value}</em>
            </li>
          ))}
        </ol>
        <p>Expected · {item.expected}</p>
        <label>
          Expected visible text {item.review ? "(required)" : "(optional)"}
          <input
            maxLength={120}
            value={choice.expected}
            placeholder={
              item.synthetic
                ? "Exact success text · {data} = " + item.synthetic
                : "Exact text after the final action"
            }
            onChange={(e) => update({ ...choice, expected: e.target.value })}
          />
        </label>
        {item.kind === "submit" && (
          <label className="toggle">
            <input
              type="checkbox"
              checked={choice.persist}
              onChange={(e) => update({ ...choice, persist: e.target.checked })}
            />
            Verify “{item.synthetic}” is initially absent, then visible after
            refresh and revisit
          </label>
        )}
        {choice.expected && (
          <p>
            Developer expectation ·{" "}
            {choice.expected.replaceAll("{data}", item.synthetic)}
            {item.heuristic
              ? " replaces the final heuristic."
              : " will be checked after these steps."}
          </p>
        )}
        <p>
          {item.permissions.join(" · ")}. {item.cleanup}
        </p>
        {item.repeatable && plan.settings.attempts > 0 && (
          <label className="toggle">
            <input
              type="checkbox"
              checked={choice.repeat}
              onChange={(e) => update({ ...choice, repeat: e.target.checked })}
            />
            Repeat failures up to {plan.settings.attempts} times. I confirm
            browser isolation resets this fixture. Write requests will be
            blocked.
          </label>
        )}
        <label className="toggle">
          <input
            type="checkbox"
            disabled={need}
            checked={selected}
            onChange={(e) => check(e.target.checked)}
          />
          Approve this workflow on disposable data
        </label>
        <section>
          <button disabled={need} onClick={() => output("library")}>
            <Save size={14} />
            Save test
          </button>
          <button disabled={need} onClick={() => output("json")}>
            SCOUT JSON
          </button>
          <button disabled={need} onClick={() => output("ts")}>
            Playwright TS
          </button>
          <button disabled={need} onClick={() => output("md")}>
            Markdown
          </button>
        </section>
        {notice && <p role="status">{notice}</p>}
        {plan.results[item.id] && <Outcome result={plan.results[item.id]} />}
      </details>
      {selected && <small className="passed">Approved</small>}
    </div>
  );
}

export default function Tesla() {
  const [cfg, set] = useState(settings),
    [plan, show] = useState<Plan>(),
    [error, fail] = useState(""),
    [waiting, wait] = useState(false),
    [choices, edit] = useState<Record<string, Choice>>({}),
    [approved, approve] = useState<string[]>([]),
    [element, filter] = useState(""),
    [results, tab] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  const mounted = useRef(false);
  const busy = waiting || !!plan?.busy;
  async function sync(key: string) {
    try {
      const p = await api<Plan>(key);
      if (!mounted.current) return;
      if (!plan) set(p.settings);
      show(p);
      wait(false);
      if (p.busy) timer.current = window.setTimeout(() => sync(key), 550);
      else if (p.phase === "complete") tab(true);
    } catch (e) {
      fail(String(e));
      wait(false);
      sessionStorage.removeItem("tesla");
    }
  }
  useEffect(() => {
    mounted.current = true;
    const key = sessionStorage.getItem("tesla");
    if (key) sync(key);
    return () => {
      mounted.current = false;
      window.clearTimeout(timer.current);
    };
  }, []);
  const choice = (id: string) =>
    choices[id] ?? { id, expected: "", persist: false, repeat: false };
  async function begin(test: boolean) {
    if (
      test &&
      !confirm(
        "Run " +
          approved.length +
          " approved workflows using synthetic data? Use only an authorized disposable environment. Tests may modify application state.",
      )
    )
      return;
    fail("");
    wait(true);
    try {
      const { id } = test
        ? await api<{ id: string }>(plan!.id + "/execute", {
            approved: approved.map((id) => ({
              ...choice(id),
              disposable: true,
            })),
          })
        : await api<{ id: string }>("discover", cfg);
      if (!test) {
        edit({});
        filter("");
        show(undefined);
      }
      approve([]);
      tab(false);
      sessionStorage.setItem("tesla", id);
      await sync(id);
    } catch (e) {
      wait(false);
      fail(String(e));
    }
  }
  async function control(action: string) {
    try {
      await api(plan!.id + "/" + action, {});
    } catch (e) {
      fail(String(e));
    }
  }
  const live = plan?.live;
  const current = live?.steps.find((s) => s.status === "running");
  const list =
    plan?.cases.filter((c) => !element || c.elements.includes(element)) ?? [];
  return (
    <main className="scout tesla">
      <aside>
        <h4>DISCOVERY SETUP</h4>
        <fieldset className="setup" disabled={busy}>
          <label>
            Application URL
            <input
              type="url"
              value={cfg.url}
              onChange={(e) => set({ ...cfg, url: e.target.value })}
              placeholder="http://localhost:3000"
            />
          </label>
          <h4>USER PROFILES</h4>
          {profiles.map((v) => (
            <label className="toggle" key={v}>
              <input
                type="checkbox"
                checked={cfg.profiles.includes(v)}
                onChange={(e) =>
                  set({
                    ...cfg,
                    profiles: e.target.checked
                      ? [...cfg.profiles, v]
                      : cfg.profiles.filter((x) => x !== v),
                  })
                }
              />
              {v}
            </label>
          ))}
          <details>
            <summary>Resource limits</summary>
            {(
              [
                "max_pages",
                "max_interactions",
                "budget_s",
                "attempts",
                "timeout_ms",
              ] as const
            ).map((k, i) => (
              <label key={k}>
                {
                  [
                    "Pages (1–8)",
                    "Step budget (3–200)",
                    "Seconds per phase (5–300)",
                    "Extra attempts (0–5)",
                    "Action timeout (ms)",
                  ][i]
                }
                <input
                  type="number"
                  value={cfg[k]}
                  onChange={(e) => set({ ...cfg, [k]: Number(e.target.value) })}
                />
              </label>
            ))}
          </details>
          <button
            className="primary"
            disabled={!cfg.url || !cfg.profiles.length}
            onClick={() => begin(false)}
          >
            <Compass size={15} />
            Discover workflows
          </button>
        </fieldset>
        <p>
          Discovery visits same-origin links without clicking controls or
          submitting forms. Use authorized test apps only. SCOUT captures local
          evidence.
        </p>
      </aside>
      <article>
        <h4>WORKSPACE　/　TESLA</h4>
        <section>
          <h1>Auto Test</h1>
          {busy && plan ? (
            <>
              <button onClick={() => control(plan.paused ? "resume" : "pause")}>
                <Pause size={14} />
                {plan.paused ? "Resume" : "Pause"}
              </button>
              <button onClick={() => control("stop")}>
                <Square size={14} />
                Stop
              </button>
            </>
          ) : (
            plan && (
              <button
                className="primary"
                disabled={!approved.length || busy}
                onClick={() => begin(true)}
              >
                <Play size={14} />
                Run approved ({approved.length})
              </button>
            )
          )}
        </section>
        {error && <p role="alert">{error}</p>}
        {waiting && <p role="status">Connecting to SCOUT…</p>}
        {!plan && !waiting && (
          <div className="empty">
            <Compass size={40} />
            <h2>Discover your first workflow</h2>Choose a target and profiles.
            Review the generated steps and define any missing expectations
            before execution.
          </div>
        )}
        {plan && (
          <>
            <p role="status">
              {plan.phase} · {time(plan.elapsed)} · {plan.coverage.spent}/
              {plan.settings.max_interactions} budget used · {plan.settings.url}
            </p>
            {plan.notice && <p className="warn">{plan.notice}</p>}
            {busy ? (
              <div className="screen">
                <section>
                  <i className="running" />
                  {live?.config.scenario?.name ?? "Interface discovery"}
                  <small>{live?.status}</small>
                </section>
                {live?.frame ? (
                  <img
                    alt="SCOUT captured frame"
                    src={
                      "/api/tesla/" +
                      plan.id +
                      "/frame?v=" +
                      live.id +
                      live.frame
                    }
                  />
                ) : (
                  <div className="standby">Waiting for a captured frame…</div>
                )}
                <section>
                  {current?.expected ||
                    live?.steps.filter((s) => s.status === "passed").at(-1)
                      ?.expected ||
                    "Preparing browser"}{" "}
                  {current?.locator}
                </section>
              </div>
            ) : (
              <>
                <Graph
                  p={plan}
                  filter={(id) => {
                    filter(id);
                    tab(false);
                  }}
                />
                <section className="switch">
                  <button aria-pressed={!results} onClick={() => tab(false)}>
                    Review ({plan.cases.length})
                  </button>
                  <button aria-pressed={results} onClick={() => tab(true)}>
                    Results & evaluation ({Object.keys(plan.results).length})
                  </button>
                  {element && !results && (
                    <button onClick={() => filter("")}>
                      {element} · Clear filter
                    </button>
                  )}
                </section>
                {results ? (
                  <Insights key={plan.id} p={plan} />
                ) : (
                  <>
                    <p>
                      Open a workflow to inspect and approve it. Editing an
                      expectation clears its approval. Repeats are optional.
                    </p>
                    {!list.length && (
                      <p>
                        No supported workflows for this selection. Review the
                        page evidence or try other profiles.
                      </p>
                    )}
                    {list.map((c) => (
                      <Review
                        key={c.id}
                        item={c}
                        plan={plan}
                        selected={approved.includes(c.id)}
                        choice={choice(c.id)}
                        check={(on) =>
                          approve(
                            on
                              ? [...approved, c.id]
                              : approved.filter((x) => x !== c.id),
                          )
                        }
                        update={(next) => {
                          edit({ ...choices, [c.id]: next });
                          approve(approved.filter((x) => x !== c.id));
                        }}
                      />
                    ))}
                  </>
                )}
              </>
            )}
          </>
        )}
      </article>
    </main>
  );
}
