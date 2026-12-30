import { useEffect, useState } from "react";
import { ArrowRight, Check, Download, Play, Square } from "lucide-react";
import { base, download, request, type Run } from "./scout-types";
import { navigate } from "./shell";
type Variant = "broken" | "fixed";
const variants: Variant[] = ["broken", "fixed"];
const live = (r?: Run) =>
  r && ["queued", "running", "paused"].includes(r.status);
const target = (v: Variant) =>
  location.origin + "/api/audits/workspace/sample/" + v + "/";
function saved(): Partial<Record<Variant, string>> {
  try {
    const data = JSON.parse(localStorage.getItem("ac.guide") || "{}");
    return Object.fromEntries(
      variants
        .filter((v) => /^[a-f0-9]{32}$/.test(data[v]))
        .map((v) => [v, data[v]]),
    );
  } catch {
    return {};
  }
}
export default function Sample() {
  const [ids, track] = useState(saved),
    [results, show] = useState<Partial<Record<Variant, Run>>>({}),
    [posting, queue] = useState(false),
    [consent, approve] = useState(false),
    [error, say] = useState(""),
    [version, retry] = useState(0);
  useEffect(() => {
    let active = true;
    const timers: number[] = [];
    async function poll(v: Variant) {
      try {
        const r = await request<Run>("/runs/" + ids[v]);
        if (!active) return;
        if (
          r.config.url !== target(v) ||
          r.config.scenario?.name !== "Add a note" ||
          r.config.scenario.url !== target(v) ||
          r.config.viewport !== "desktop" ||
          r.config.scenario.steps.length !== 2 ||
          r.config.scenario.steps[0].action !== "click" ||
          r.config.scenario.steps[0].target !== "Add note" ||
          r.config.scenario.steps[1].action !== "assert_text" ||
          r.config.scenario.steps[1].value !== "1 note"
        )
          throw Error(
            "Sample moved. Restart the walkthrough from Preferences.",
          );
        show((prev) => ({ ...prev, [v]: r }));
        if (live(r)) timers.push(window.setTimeout(() => poll(v), 500));
      } catch (e) {
        if (active) say(String(e));
      }
    }
    variants.forEach((v) => {
      if (ids[v]) poll(v);
    });
    return () => {
      active = false;
      timers.forEach(clearTimeout);
    };
  }, [ids, version]);
  const broken = results.broken,
    fixed = results.fixed;
  const failed =
    broken?.status === "failed" &&
    broken.steps.some(
      (s) => s.action === "assert_text" && s.status === "failed",
    );
  const verified =
    failed &&
    fixed?.status === "passed" &&
    fixed.steps.some(
      (s) => s.action === "assert_text" && s.status === "passed",
    );
  const variant: Variant = failed ? "fixed" : "broken";
  const running = variants.find(
    (v) => live(results[v]) || (ids[v] && !results[v]),
  );
  async function start() {
    queue(true);
    approve(false);
    say("");
    try {
      const url = target(variant);
      const { id } = await request<{ id: string }>("/runs", {
        url,
        viewport: "desktop",
        timeout_ms: 2000,
        budget_s: 25,
        scenario: {
          name: "Add a note",
          url,
          steps: [
            { action: "click", target: "Add note" },
            { action: "assert_text", value: "1 note" },
          ],
        },
      });
      const next = { ...ids, [variant]: id };
      localStorage.setItem("ac.guide", JSON.stringify(next));
      show((p) => ({ ...p, [variant]: undefined }));
      track(next);
    } catch (e) {
      say(String(e));
    } finally {
      queue(false);
    }
  }
  return (
    <main className="desk lesson">
      <div className="row head">
        <div>
          <h1>Field notes</h1>
          <p>Guided sample · Disposable local app</p>
        </div>
        <button
          onClick={() => {
            localStorage.setItem("ac.skip", "yes");
            navigate("overview");
          }}
        >
          {verified ? "Finish walkthrough" : "Save & exit"}
        </button>
      </div>
      <ol className="steps">
        {["Review test", "Inspect failure", "Check correction"].map((s, i) => (
          <li
            className={
              verified || (failed && i < 2)
                ? "done"
                : i === (failed ? 2 : 0)
                  ? "now"
                  : ""
            }
            key={i}
          >
            <span>{verified || (failed && i < 2) ? <Check /> : i + 1}</span>
            {s}
          </li>
        ))}
      </ol>
      <div className="surface">
        <div className="eyebrow">DEVELOPER EXPECTATION</div>
        <h2>Adding a note should update the count</h2>
        <p>
          Open Field notes on desktop → click “Add note” once → expect the exact
          text “1 note”. SCOUT saves a screenshot and a local step report. No AI
          or source changes.
        </p>
      </div>
      <div className="split">
        {variants.map((v) => {
          const r = results[v],
            shot = r?.steps.findLast((s) => s.screenshot)?.screenshot;
          return (
            <div className="surface" key={v}>
              <div className="row">
                <h2>{v === "broken" ? "Original" : "Corrected fixture"}</h2>
                <span className={"tag " + r?.status}>
                  {r?.status || "untested"}
                </span>
              </div>
              {r ? (
                <>
                  {r.steps.map((s) => (
                    <div key={s.id} className="row detail">
                      <span>
                        {s.locator ||
                          (s.action === "load" ? "Open page" : s.expected)}
                      </span>
                      <span className={s.status}>{s.status}</span>
                    </div>
                  ))}
                  {r.message && <p>{r.message}</p>}
                  {shot && (
                    <a
                      className="frame-shot"
                      target="_blank"
                      rel="noreferrer"
                      href={base + "/runs/" + r.id + "/files/" + shot}
                    >
                      <img
                        src={base + "/runs/" + r.id + "/files/" + shot}
                        alt={v + " fixture at the recorded step"}
                      />
                    </a>
                  )}
                  <details>
                    <summary>Step evidence</summary>
                    {r.steps.map((s) => (
                      <p key={s.id}>
                        {s.expected} · {s.actual} · {s.duration_ms} ms
                      </p>
                    ))}
                    <button onClick={() => download("field-notes-" + v, r)}>
                      <Download /> Export run
                    </button>
                  </details>
                </>
              ) : (
                <p>
                  {v === "broken"
                    ? "Start the inspection below to collect browser evidence."
                    : "Run the identical assertion here after observing the original failure."}
                </p>
              )}
            </div>
          );
        })}
      </div>
      {failed && (
        <div className="surface">
          <h2>Why the count stays at zero</h2>
          <p>
            The click completed, but the expected text did not appear. In this
            seeded fixture, the click handler only updates the count when fixed
            mode is enabled. Compare the supplied corrected variant using the
            same assertion.
          </p>
          <pre>
            <code>
              <span className="warning">if (fixed)</span>{" "}
              el("count").textContent = <span className="passed">"1 note"</span>
            </code>
          </pre>
          <p>
            Recommended change · Update the count after a successful add. Test
            repeated clicks separately.
          </p>
        </div>
      )}
      {error && (
        <div role="alert">
          {error}
          <button
            onClick={() => {
              say("");
              retry(version + 1);
            }}
          >
            Retry connection
          </button>
        </div>
      )}
      <div className="surface" aria-live="polite">
        {running ? (
          <div className="row">
            <h2>Waiting for {running} evidence</h2>
            <button
              onClick={() =>
                request("/runs/" + ids[running] + "/stop", {}).catch((e) =>
                  say(String(e)),
                )
              }
            >
              <Square /> Stop test
            </button>
          </div>
        ) : verified ? (
          <>
            <h2>Correction verified for one click</h2>
            <p>
              The same assertion passed on the corrected fixture. Other actions,
              persistence and application readiness remain untested.
            </p>
            <button className="primary" onClick={() => navigate("audit")}>
              Check my app <ArrowRight />
            </button>
          </>
        ) : (
          <>
            {results[variant] && (
              <p>
                Review the recorded outcome before retrying. Check Environment
                if the browser could not launch.
              </p>
            )}
            <label className="permission">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => approve(e.target.checked)}
              />{" "}
              I approve one {ids[variant] ? "repeat " : ""}visit and click on
              the {variant === "fixed" ? "corrected" : "original"} sample.
              Interactions can change app data.
            </label>
            <button
              className="primary"
              disabled={posting || !consent}
              onClick={start}
            >
              <Play />
              {variant === "broken" ? "Start inspection" : "Verify correction"}
            </button>
            <p>
              Choose Stop test during a run. Leaving the page keeps the job
              running locally.
            </p>
          </>
        )}
      </div>
    </main>
  );
}
