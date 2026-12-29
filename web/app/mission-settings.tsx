import { useState, useId } from "react";
import { selection, type Choice } from "./model-choice";
import { api } from "./audit-api";
type Rule = {
  id: string;
  after: string[];
  priority: number;
  review: boolean;
  timeout?: number;
};
export const defaults = {
  mode: "deterministic",
  parallel: 1,
  memory_mib: 1536,
  max_tasks: 16,
  retries: 0,
  timeout: 300,
  custom: [] as Rule[],
  inference: {
    kind: "ollama",
    external: false,
    model: "",
    share: false,
    context: 4096,
    output: 512,
    retries: 0,
    timeout: 45,
    model_mib: 4096,
    cache: false,
    stream: true,
  },
};
type Config = typeof defaults;
export function taskIds(selected: string[], profile: string, flow: boolean) {
  const has = (name: string) => selected.includes(name);
  return [
    ...["Atlas", "Sherlock", "Orbit"]
      .filter(has)
      .map((n) => (n === "Atlas" ? "project" : n.toLowerCase())),
    ...(profile === "both" ? ["desktop", "mobile"] : [profile]).flatMap((p) =>
      [
        has("SCOUT") || has("TESLA") ? "survey" : "",
        has("PIXEL") ? "pixel" : "",
        has("BOLT") ? "bolt" : "",
      ]
        .filter(Boolean)
        .map((n) => n + "-" + p),
    ),
    ...(flow || has("Nexus") ? ["workflow"] : []),
  ];
}
export function payload(c: Config, ids: string[]) {
  return {
    ...c,
    custom:
      c.mode === "custom"
        ? c.custom
            .filter((t) => ids.includes(t.id))
            .map((t) => ({
              ...t,
              after: t.after.filter((d) => ids.includes(d)),
            }))
        : [],
    inference: c.mode === "assisted" ? c.inference : null,
  };
}
function numberField(
  label: string,
  value: number,
  min: number,
  max: number,
  set: (n: number) => void,
) {
  return (
    <label>
      {label}
      <input
        required
        type="number"
        min={min}
        max={max}
        value={value}
        onChange={(e) => set(Number(e.target.value))}
      />
    </label>
  );
}
export default function Settings({
  config: c,
  set,
  ids,
}: {
  config: Config;
  set: (c: Config) => void;
  ids: string[];
}) {
  return (
    <section className="mc-config">
      <h4>04 &nbsp; ATLAS ORCHESTRATION</h4>
      <div className="ac-grid">
        <label>
          Execution mode
          <select
            value={c.mode}
            onChange={(e) =>
              set({
                ...c,
                mode: e.target.value,
                inference: { ...c.inference, share: false, external: false },
              })
            }
          >
            <option value="deterministic">Deterministic audit</option>
            <option value="prepare">Prepare local investigation</option>
            <option value="custom">Custom workflow</option>
            <option value="assisted">AI-assisted planning</option>
          </select>
        </label>
        {numberField("Parallel tasks", c.parallel, 1, 4, (parallel) =>
          set({ ...c, parallel }),
        )}
        {numberField(
          "Reservations (MiB)",
          c.memory_mib,
          32,
          16384,
          (memory_mib) => set({ ...c, memory_mib }),
        )}
        {numberField("Task starts", c.max_tasks, 1, 16, (max_tasks) =>
          set({ ...c, max_tasks }),
        )}
        {numberField("Task ceiling (s)", c.timeout, 1, 300, (timeout) =>
          set({ ...c, timeout }),
        )}
        {numberField("File read retries", c.retries, 0, 2, (retries) =>
          set({ ...c, retries }),
        )}
      </div>
      <small>
        One browser at a time per audit. Estimates guide scheduling. Pauses and
        reviews count toward the audit time limit.
      </small>
      {c.mode === "prepare" && (
        <p>
          Build a shortlist of local evidence after testing. No model
          connection.
        </p>
      )}
      {c.mode === "custom" &&
        ids.map((id) => {
          const t = c.custom.find((t) => t.id === id) ?? {
            id,
            after: [],
            priority: 5,
            review: false,
          };
          function change(p: Partial<Rule>) {
            set({
              ...c,
              custom: [...c.custom.filter((r) => r.id !== id), { ...t, ...p }],
            });
          }
          return (
            <details key={id} className="mc-row">
              <summary>
                {id} · priority {t.priority}
                {t.review ? " · approval required" : ""}
              </summary>
              <div className="px-line">
                {numberField(
                  "Priority for " + id,
                  t.priority,
                  0,
                  10,
                  (priority) => change({ priority }),
                )}
                {numberField(
                  "Timeout for " + id,
                  t.timeout ?? c.timeout,
                  1,
                  300,
                  (timeout) => change({ timeout }),
                )}
                <label>
                  <input
                    type="checkbox"
                    checked={t.review}
                    onChange={(e) => change({ review: e.target.checked })}
                  />{" "}
                  Review {id} before starting
                </label>
              </div>
              {ids.length > 1 && (
                <div className="mc-line">
                  Run after{" "}
                  {ids
                    .filter((d) => id !== d)
                    .map((d) => {
                      const required =
                        id === "workflow" && d === "survey-desktop";
                      return (
                        <label key={d}>
                          <input
                            type="checkbox"
                            disabled={required}
                            checked={required || t.after.includes(d)}
                            onChange={(e) =>
                              change({
                                after: e.target.checked
                                  ? [...t.after, d]
                                  : t.after.filter((x) => x !== d),
                              })
                            }
                          />
                          {d}
                        </label>
                      );
                    })}
                </div>
              )}
            </details>
          );
        })}
      {c.mode === "assisted" && (
        <div className="px-review">
          <p>
            ATLAS proposes priorities and time limits for review. Provider
            failures fall back to deterministic scheduling.
          </p>
          <InferenceFields
            ai={c.inference}
            set={(inference) => set({ ...c, inference })}
          />{" "}
        </div>
      )}
    </section>
  );
}

type AI = Config["inference"];
export function InferenceFields({
  ai,
  set,
  watson = false,
  source = false,
  localOnly = false,
}: {
  ai: AI;
  set: (ai: AI) => void;
  watson?: boolean;
  source?: boolean;
  localOnly?: boolean;
}) {
  const listId = useId();
  const [chosen, pick] = useState<Choice>();
  const task = watson ? (source ? "code" : "watson") : "atlas";
  const managed = ai.model.startsWith("managed/");
  const [scope, scopeFor] = useState("");
  const current =
    chosen?.handle === ai.model && scope === task ? chosen : undefined;
  const [models, list] = useState<string[]>([]),
    [status, say] = useState("");

  const edit = (change: Partial<AI>) => set({ ...ai, ...change });
  return (
    <>
      <div className="px-line">
        <button
          type="button"
          onClick={async () => {
            try {
              const ch = await selection(task, localOnly);
              const { context, output, model_mib, timeout, provider, retries } =
                ch.profile;
              pick(ch);
              scopeFor(task);
              say("");
              set({
                ...defaults.inference,
                model: ch.handle,
                context,
                output,
                timeout,
                retries,
                model_mib,
                stream: false,
                kind: provider === "ollama" ? "ollama" : "compatible",
              });
            } catch (e) {
              say(String(e));
            }
          }}
        >
          Use AI Settings
        </button>
        {managed && (
          <button
            type="button"
            onClick={() => {
              set(defaults.inference);
              say("");
            }}
          >
            Use manual settings
          </button>
        )}
      </div>
      <small role="status">{status}</small>
      {managed ? (
        current ? (
          <p>
            <strong>
              {current.profile.provider} · {current.profile.model}
            </strong>
            {current.endpoint} · {current.profile.context} context ·{" "}
            {current.profile.output} output · {current.profile.timeout}s ·{" "}
            {current.profile.retries} retries
            <br />
            {current.categories}
          </p>
        ) : (
          <p role="alert">
            Reload AI Settings to review this selection.
            <select required aria-label="Model review">
              <option value="">Use AI Settings to review</option>
            </select>
          </p>
        )
      ) : (
        <>
          <div className="px-line">
            <label>
              Provider
              <select
                value={ai.kind}
                onChange={(e) => {
                  list([]);
                  say("");
                  edit({
                    kind: e.target.value,
                    external: false,
                    share: false,
                    model: "",
                  });
                }}
              >
                <option value="ollama">Ollama · installed locally</option>
                {!localOnly && (
                  <option value="compatible">
                    Configured compatible endpoint
                  </option>
                )}
              </select>
            </label>
            <label>
              Model
              <input
                required
                list={listId}
                value={ai.model}
                onChange={(e) => edit({ model: e.target.value, share: false })}
              />
            </label>
            <datalist id={listId}>
              {models.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </datalist>
            <button
              type="button"
              disabled={ai.kind === "compatible" && !ai.external}
              onClick={async () => {
                say("Connecting…");
                try {
                  const r = await api<{ models: string[] }>("/providers", {
                    kind: ai.kind,
                    external: ai.external,
                  });
                  list(r.models);
                  say(
                    r.models.length + " models found · " + r.models.join(", "),
                  );
                } catch (e) {
                  list([]);
                  say(String(e));
                }
              }}
            >
              Check connection
            </button>
          </div>
          <div className="ac-grid">
            {numberField("Context tokens", ai.context, 1024, 8192, (context) =>
              edit({ context }),
            )}
            {numberField("Output tokens", ai.output, 128, 1536, (output) =>
              edit({ output }),
            )}
            {numberField("Inference limit (s)", ai.timeout, 2, 120, (timeout) =>
              edit({ timeout }),
            )}
            {numberField("Provider retries", ai.retries, 0, 1, (retries) =>
              edit({ retries }),
            )}
            {ai.kind === "ollama" &&
              numberField(
                "Model size (MiB)",
                ai.model_mib,
                512,
                16384,
                (model_mib) => edit({ model_mib }),
              )}
          </div>
          <label>
            <input
              type="checkbox"
              checked={ai.stream}
              onChange={(e) => edit({ stream: e.target.checked })}
            />{" "}
            Stream response
          </label>
          {ai.kind === "ollama" && (
            <label>
              <input
                type="checkbox"
                checked={ai.cache}
                onChange={(e) => edit({ cache: e.target.checked })}
              />{" "}
              Reuse identical results locally for five minutes
            </label>
          )}
        </>
      )}
      {ai.kind !== "ollama" && (
        <label>
          <input
            required
            type="checkbox"
            checked={ai.external}
            onChange={(e) => edit({ external: e.target.checked, share: false })}
          />{" "}
          I approve requests to the server-configured external endpoint.
          Provider fees may apply.
        </label>
      )}
      <label>
        <input
          required
          type="checkbox"
          checked={ai.share}
          onChange={(e) => edit({ share: e.target.checked })}
        />{" "}
        {watson
          ? "Send check labels, grouped IDs, outcomes, numeric measurements and local leads for this investigation."
          : "Send capability IDs, limits and evidence labels to this model for this run."}
      </label>
    </>
  );
}
