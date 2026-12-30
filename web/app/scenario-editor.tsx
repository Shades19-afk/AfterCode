import { useState, useRef } from "react";
import { Plus, Copy, Upload, Play, Save, ArrowUp, Trash2 } from "lucide-react";
import {
  type Step,
  type Scenario,
  type Definition,
  type Project,
  request,
  download,
  project,
} from "./scout-types";

const actions =
  "navigate click fill select upload scroll hover press refresh back wait assert_text assert_visible assert_url assert_state screenshot tap rotate keyboard network double interrupt assert_page assert_absent".split(
    " ",
  );
const roles =
  "button link textbox checkbox radio combobox option switch heading tab status menuitem spinbutton searchbox slider listitem dialog progressbar alert".split(
    " ",
  );
const hints: Record<string, string> = {
  keyboard: "Tab, Enter, Space or Escape",
  network: "slow, offline or online",
  assert_page: "nonempty, ready, feedback, changed or focus",
  assert_absent: "Text that must be absent",
  navigate: "Path /page",
  assert_url: "Expected path /page",
  fill: "Synthetic text",
  select: "Option label",
  scroll: "Pixels (signed)",
  press: "Key, e.g. Enter",
  assert_text: "Exact visible text",
  assert_state:
    "checked, unchecked, enabled, disabled, hidden, empty, valid, invalid, selected, expanded, uploaded, focused, option:… or value:…",
};
const blank = (): Definition => ({
  project_id: null,
  scenario: { name: "", url: "", steps: [{ action: "assert_text" }] },
});
export default function Editor({
  projects,
  items,
  refresh,
  run,
}: {
  projects: Project[];
  items: Definition[];
  refresh: () => Promise<void>;
  run: (d: Definition) => void;
}) {
  const [draft, set] = useState<Definition>(blank),
    [notice, say] = useState(""),
    [saving, busy] = useState(false),
    [filter, choose] = useState("all");
  const input = useRef<HTMLInputElement>(null);
  const sc = draft.scenario;
  function update(data: Partial<Scenario>) {
    say("");
    set({ ...draft, scenario: { ...sc, ...data } });
  }
  function edit(i: number, next: Step) {
    update({ steps: sc.steps.map((s, j) => (j === i ? next : s)) });
  }
  function load(d: Definition) {
    set(d);
    say("");
  }
  async function save() {
    busy(true);
    say("");
    try {
      const item = await request<{ id: number }>(
        "/library" + (draft.id ? "?key=" + draft.id : ""),
        { scenario: sc, project_id: draft.project_id },
      );
      set({ ...draft, id: item.id });
      await refresh();
      say("Saved");
    } catch (e) {
      say(String(e));
    } finally {
      busy(false);
    }
  }
  async function upload(file: File) {
    try {
      if (file.size > 65536) throw Error("Maximum size is 64 KiB");
      const value = JSON.parse(await file.text());
      if (
        !value ||
        typeof value.name !== "string" ||
        typeof value.url !== "string" ||
        !Array.isArray(value.steps) ||
        value.steps.length > 50 ||
        value.steps.some(
          (s: Step) =>
            !actions.includes(s?.action) ||
            ["by", "role", "target", "value"].some(
              (k) => k in s && typeof s[k as keyof Step] !== "string",
            ),
        )
      )
        throw Error("Invalid scenario format");
      load({ scenario: value, project_id: draft.project_id });
      say("Review imported steps before saving.");
    } catch (e) {
      say(String(e));
    }
  }
  return (
    <main className="scout">
      <aside>
        <button className="primary" onClick={() => load(blank())}>
          <Plus size={16} />
          New scenario
        </button>
        <button onClick={() => input.current?.click()}>
          <Upload size={15} />
          Import JSON
        </button>
        <input
          ref={input}
          hidden
          type="file"
          accept=".json"
          aria-label="Import scenario JSON"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) upload(file);
            e.target.value = "";
          }}
        />
        <h4>SAVED TESTS</h4>
        <select
          aria-label="Filter by project"
          value={filter}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="all">All projects</option>
          <option value="">Unassigned</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {project(p)}
            </option>
          ))}
        </select>
        {items
          .filter(
            (d) => filter === "all" || String(d.project_id ?? "") === filter,
          )
          .map((d) => (
            <button
              key={d.id}
              className={d.id === draft.id ? "active" : ""}
              onClick={() => load(d)}
            >
              {d.scenario.name}
            </button>
          ))}
        {!items.length && <p>Save your first reusable browser test.</p>}
      </aside>
      <article>
        <h4>SCOUT　/　TEST LIBRARY</h4>
        <section>
          <h1>{draft.id ? "Edit scenario" : "New scenario"}</h1>
          <button
            disabled={!draft.id}
            onClick={() =>
              load({
                ...draft,
                id: undefined,
                scenario: { ...sc, name: sc.name + " copy" },
              })
            }
          >
            <Copy size={15} />
            Duplicate
          </button>
          <button onClick={() => download("scenario", sc)}>JSON</button>
          <button className="primary" disabled={saving} onClick={save}>
            <Save size={15} />
            {saving ? "Saving…" : "Save"}
          </button>
        </section>
        <p>
          SCOUT opens the URL first. Use synthetic values only. Saved steps and
          input values are visible in local reports.
        </p>
        <div className="fields">
          <label>
            Name
            <input
              value={sc.name}
              onChange={(e) => update({ name: e.target.value })}
            />
          </label>
          <label>
            Project
            <select
              value={draft.project_id ?? ""}
              onChange={(e) =>
                load({ ...draft, project_id: Number(e.target.value) || null })
              }
            >
              <option value="">Unassigned</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {project(p)}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Application URL
          <input
            placeholder="http://localhost:3000"
            value={sc.url}
            onChange={(e) => update({ url: e.target.value })}
          />
        </label>
        <section>
          <h2>Steps · {sc.steps.length}</h2>
          <button onClick={() => run(draft)}>
            <Play size={14} />
            Review & run
          </button>
        </section>
        {notice && (
          <p role={notice.startsWith("Error") ? "alert" : "status"}>{notice}</p>
        )}
        {sc.steps.map((s, i) => {
          const by = s.by ?? "role";
          const targeted = [
            "tap",
            "double",
            "click",
            "fill",
            "select",
            "upload",
            "hover",
            "press",
            "wait",
            "assert_visible",
            "assert_state",
            "assert_text",
          ].includes(s.action);
          return (
            <fieldset key={i}>
              <legend>Step {i + 1}</legend>
              <section>
                <select
                  aria-label={"Action " + (i + 1)}
                  value={s.action}
                  onChange={(e) => edit(i, { action: e.target.value })}
                >
                  {actions.map((a) => (
                    <option key={a} value={a}>
                      {a.replace("_", " ")}
                    </option>
                  ))}
                </select>
                <button
                  aria-label="Move step up"
                  disabled={!i}
                  onClick={() => {
                    const steps = [...sc.steps];
                    steps.splice(i, 1);
                    steps.splice(i - 1, 0, s);
                    update({ steps });
                  }}
                >
                  <ArrowUp size={15} />
                </button>
                <button
                  aria-label="Remove step"
                  onClick={() =>
                    update({ steps: sc.steps.filter((_, j) => j !== i) })
                  }
                >
                  <Trash2 size={15} />
                </button>
              </section>
              <div className="fields">
                {targeted && (
                  <>
                    <label>
                      Find by
                      <select
                        value={by}
                        onChange={(e) => edit(i, { ...s, by: e.target.value })}
                      >
                        {["role", "label", "text", "testid"].map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    </label>
                    {by === "role" && (
                      <label>
                        Role
                        <select
                          value={s.role ?? "button"}
                          onChange={(e) =>
                            edit(i, { ...s, role: e.target.value })
                          }
                        >
                          {roles.map((v) => (
                            <option key={v}>{v}</option>
                          ))}
                        </select>
                      </label>
                    )}
                    <label>
                      Target {s.action === "assert_text" ? "(optional)" : ""}
                      <input
                        value={s.target ?? ""}
                        onChange={(e) =>
                          edit(i, { ...s, target: e.target.value })
                        }
                      />
                    </label>
                  </>
                )}
                {hints[s.action] && (
                  <label>
                    {hints[s.action]}
                    <input
                      value={s.value ?? ""}
                      onChange={(e) => edit(i, { ...s, value: e.target.value })}
                    />
                  </label>
                )}
              </div>
              {s.action === "upload" && (
                <p>Attaches the built-in synthetic sample.txt file.</p>
              )}
            </fieldset>
          );
        })}
        <button
          disabled={sc.steps.length >= 50}
          onClick={() => update({ steps: [...sc.steps, { action: "click" }] })}
        >
          <Plus size={14} />
          Add step
        </button>
      </article>
    </main>
  );
}
