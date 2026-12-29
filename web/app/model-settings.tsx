import { useState, useEffect, type ReactNode } from "react";
import {
  Activity,
  ShieldCheck,
  Server,
  Cloud,
  SlidersHorizontal,
  GitCompareArrows,
} from "lucide-react";
import { api } from "./audit-api";
import type { Profile } from "./model-choice";
import "./model-settings.css";

type Settings = {
  local_only: boolean;
  profiles: Profile[];
  default: string;
  overrides: Record<string, string>;
  concurrency: number;
  requests: number | null;
  tokens: number | null;
  usd: number | null;
};
type Health = { at: string; state: string };
type Catalog = {
  model: string;
  capabilities: string[];
  context?: number;
  mib?: number;
};
type Dashboard = {
  settings: Settings;
  providers: Record<
    string,
    {
      configured: boolean;
      storage: string | null;
      endpoint: string;
      check: Health | null;
    }
  >;
  vault: boolean;
  tasks: Record<string, string>;
  review: string;
};
type Props = { d: Dashboard; save: (s: Settings) => Promise<void> };
const names: Record<string, string> = {
  ollama: "Ollama",
  openai: "OpenAI",
  gemini: "Google Gemini",
  anthropic: "Anthropic Claude",
  openrouter: "OpenRouter",
  compatible: "OpenAI-compatible",
};
const tasks: Record<string, string> = {
  atlas: "ATLAS planning",
  watson: "WATSON investigation",
  code: "Code intelligence",
  forge: "FORGE generation",
  embeddings: "Embedding generation",
  requirements: "Requirement interpretation",
  reports: "Report generation",
};
const id = (p: Profile) => p.provider + "/" + p.model;
const money = (n: number | null) =>
  n == null ? "Unknown" : "$" + n.toFixed(6);
function Tick({
  value,
  set,
  children,
}: {
  value: boolean;
  set: (v: boolean) => void;
  children: ReactNode;
}) {
  return (
    <label className="ai-tick">
      <input
        type="checkbox"
        checked={value}
        onChange={(e) => set(e.target.checked)}
      />
      {children}
    </label>
  );
}
function numeric(
  label: string,
  v: number | null,
  min: number,
  max: number,
  change: (v: number) => void,
  step = "1",
  clear?: () => void,
) {
  return (
    <label>
      {label}
      <input
        type="number"
        placeholder={clear ? "Optional" : undefined}
        required={!clear}
        min={min}
        max={max}
        step={step}
        value={v ?? ""}
        onChange={(e) =>
          !e.target.value && clear ? clear() : change(+e.target.value)
        }
      />
    </label>
  );
}
function Machine() {
  type Device = {
    threads: number;
    ram?: number;
    available?: number;
    gpus: { name: string; total: number; free: number }[];
  };
  const [device, set] = useState<Device>();
  useEffect(() => {
    api<Device>("/models/hardware")
      .then(set)
      .catch(() => set(undefined));
  }, []);
  return (
    <details className="ai-device">
      <summary>Local hardware &amp; troubleshooting</summary>
      <p>
        {device?.threads ?? "Unknown"} logical CPUs ·{" "}
        {device?.ram
          ? device.available + " / " + device.ram + " MiB RAM available"
          : "RAM unknown"}
      </p>
      {device?.gpus.length ? (
        device.gpus.map((g, i) => (
          <p key={i}>
            {g.name} · {g.free} / {g.total} MiB GPU memory free
          </p>
        ))
      ) : (
        <p>
          GPU metrics unavailable. Ollama handles acceleration automatically.
        </p>
      )}
      <p>
        Start Ollama and check that <code>ollama list</code> includes your
        model. Use a single request and 4096 context tokens for a 6 GB GPU.
        Reduce context or select CPU if memory is tight. File size alone cannot
        guarantee a fit. AfterCode never downloads a model.
      </p>
    </details>
  );
}

function ProviderPanel({
  d,
  save,
  replace,
}: { replace: (r: Dashboard) => void } & Props) {
  const [kind, select] = useState("ollama");
  return (
    <div className="ai-panels">
      <div className="ai-providers">
        <h2>Providers</h2>
        {Object.entries(d.providers).map(([k, v]) => (
          <button key={k} aria-pressed={k === kind} onClick={() => select(k)}>
            {k === "ollama" ? <Server size={18} /> : <Cloud size={18} />}
            <span>
              {names[k]}
              <small>
                {k === "ollama"
                  ? "Local service"
                  : v.configured
                    ? "Configured · " + v.storage
                    : "Disconnected"}
              </small>
            </span>
          </button>
        ))}
      </div>
      <div>
        <Connection key={kind} {...{ kind, d, save, replace }} />
      </div>
    </div>
  );
}
function Connection({
  kind,
  d,
  save,
  replace,
}: { kind: string; replace: (r: Dashboard) => void } & Props) {
  const info = d.providers[kind],
    local = kind === "ollama";
  const [endpoint, url] = useState(info.endpoint),
    [storage, store] = useState(d.vault ? "system" : "session"),
    [key, secret] = useState(""),
    [external, approve] = useState(false),
    [busy, setBusy] = useState(false),
    [error, say] = useState(""),
    [catalog, list] = useState<Catalog[]>([]),
    [health, check] = useState(info.check),
    [model, pick] = useState<string>(""),
    [confirm, ask] = useState(false);
  async function act(path: string) {
    setBusy(true);
    say("");
    approve(false);
    list([]);
    check(null);
    pick("");
    ask(false);
    const spec = {
      provider: kind,
      key,
      storage,
      endpoint: kind === "compatible" ? endpoint : "",
    };
    secret("");
    try {
      if (path === "test") {
        const r = await api<{ models: Catalog[]; check: Health }>(
          "/models/test",
          { provider: kind, external },
        );
        list(r.models);
        check(r.check);
      } else {
        const r = await api<Dashboard>(
          "/models/" + path,
          path === "connect" ? spec : { provider: kind },
        );
        replace(r);
        url(r.providers[kind].endpoint);
      }
    } catch (e) {
      say(String(e));
    } finally {
      setBusy(false);
    }
  }
  const item = catalog.find((x) => x.model === model);
  return (
    <>
      <article>
        <div className="ai-row">
          <h2>{names[kind]}</h2>
          <span className={local ? "pass" : "warn"}>
            {local ? "On device" : "External · fees may apply"}
          </span>
        </div>
        <p>
          {info.endpoint ||
            "Set the trusted API base including the version path."}
        </p>
        <fieldset disabled={busy}>
          {local ? (
            <Machine />
          ) : (
            <>
              {kind === "compatible" && (
                <label>
                  API base URL
                  <input
                    autoComplete="off"
                    placeholder="https://example.org/v1"
                    value={endpoint}
                    onChange={(e) => url(e.target.value)}
                  />
                </label>
              )}
              <div className="ai-fields">
                <label>
                  API key {kind === "compatible" ? "(optional)" : ""}
                  <input
                    type="password"
                    maxLength={4096}
                    autoComplete="new-password"
                    spellCheck={false}
                    placeholder={
                      info.configured ? "••••••••" : "Enter credential"
                    }
                    value={key}
                    onChange={(e) => secret(e.target.value)}
                  />
                </label>
                <label>
                  Credential storage
                  <select
                    value={storage}
                    onChange={(e) => store(e.target.value)}
                  >
                    <option value="system" disabled={!d.vault}>
                      System vault
                    </option>
                    <option value="session">Server session only</option>
                  </select>
                </label>
              </div>
              <p>
                Session keys expire on server restart. Saving credentials makes
                no provider request.
              </p>
              <div className="ai-row">
                <button
                  disabled={kind === "compatible" ? !endpoint : !key}
                  onClick={() => act("connect")}
                >
                  {info.configured ? "Replace connection" : "Save connection"}
                </button>
                {info.storage && (
                  <button onClick={() => ask(!confirm)}>
                    {confirm ? "Keep connection" : "Disconnect"}
                  </button>
                )}
                {confirm && (
                  <button className="warn" onClick={() => act("disconnect")}>
                    Remove credential and profiles
                  </button>
                )}
              </div>
              {d.settings.local_only ? (
                <p>
                  Local-only mode blocks external checks. Change this in Routing
                  &amp; limits.
                </p>
              ) : (
                <Tick value={external} set={approve}>
                  Approve a model list request to the saved endpoint with the
                  saved credential. No project data.
                </Tick>
              )}
            </>
          )}
          <div className="ai-row">
            <button
              disabled={
                busy ||
                !info.configured ||
                (!local && (d.settings.local_only || !external))
              }
              onClick={() => act("test")}
            >
              {busy ? "Working…" : "Test & discover"}
            </button>
            <span className={error ? "warn" : ""} role="status">
              {error ||
                (health
                  ? health.state + " · " + new Date(health.at).toLocaleString()
                  : "Connection untested")}
            </span>
          </div>
        </fieldset>
      </article>
      <article>
        <h2>Available models</h2>
        <p>
          Discovery reads the provider catalog. Verify that a model supports the
          selected task before using it.
        </p>
        {catalog.length > 0 && (
          <label>
            Discovered models
            <select value={model} onChange={(e) => pick(e.target.value)}>
              <option value="">Choose a model</option>
              {catalog.map((c) => (
                <option key={c.model} value={c.model}>
                  {c.model} ·{" "}
                  {c.capabilities.join(", ") || "Capabilities unknown"}
                </option>
              ))}
            </select>
          </label>
        )}
        {item && (
          <p>
            {item.capabilities.join(" · ") || "Capabilities unknown"} ·{" "}
            {item.context ?? "Unknown"} context{" "}
            {item.mib && "· " + item.mib + " MiB"}
          </p>
        )}
        <div className="ai-row">
          {d.settings.profiles
            .filter((p) => p.provider === kind)
            .map((p) => (
              <button key={p.model} onClick={() => pick(p.model)}>
                {p.model}
              </button>
            ))}
          <button onClick={() => pick("")}>New profile</button>
        </div>
        <Editor
          key={model + "-" + d.review}
          {...{ kind, d, save, model, item }}
        />
      </article>
    </>
  );
}

function Editor({
  kind,
  d,
  save,
  model,
  item,
}: Props & { kind: string; model: string; item?: Catalog }) {
  const s = d.settings,
    local = kind === "ollama",
    existing = s.profiles.find((p) => p.provider === kind && p.model === model);
  const [p, set] = useState<Profile>(
    existing ?? {
      provider: kind,
      model,
      context: 4096,
      output: 512,
      timeout: 60,
      retries: 0,
      device: "auto",
      model_mib: 4096,
      capability:
        item?.capabilities.includes("embedding") &&
        !item.capabilities.includes("completion")
          ? "embedding"
          : "chat",
      cache: false,
      temperature: null,
      input_price: null,
      output_price: null,
    },
  );
  function edit(delta: Partial<Profile>) {
    set({ ...p, ...delta });
  }
  const chat = p.capability === "chat";
  const others = s.profiles.filter((x) => id(x) !== id(p));
  function remove() {
    const overrides = { ...s.overrides };
    for (const t in overrides) if (overrides[t] === id(p)) overrides[t] = "off";
    save({
      ...s,
      profiles: others,
      overrides,
      default: s.default === id(p) ? "off" : s.default,
    });
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save({ ...s, profiles: [...others, p] });
      }}
    >
      <div className="ai-fields">
        <label>
          Model ID
          <input
            required
            readOnly={!!existing}
            value={p.model}
            maxLength={128}
            onChange={(e) => edit({ model: e.target.value })}
          />
        </label>
        <label>
          Capability
          <select
            disabled={!local || !!existing}
            value={p.capability}
            onChange={(e) =>
              edit({
                capability: e.target.value as Profile["capability"],
                cache: false,
                retries: 0,
                temperature: null,
              })
            }
          >
            <option value="chat">Structured chat</option>
            {local && <option value="embedding">Embeddings</option>}
          </select>
        </label>
        {numeric("Context tokens", p.context, 1024, 8192, (context) =>
          edit({ context }),
        )}
        {chat &&
          numeric("Output limit", p.output, 128, 1536, (output) =>
            edit({ output }),
          )}
        {numeric("Timeout (s)", p.timeout, 2, 120, (timeout) =>
          edit({ timeout }),
        )}
        {chat &&
          numeric("Transient retries", p.retries, 0, 1, (retries) =>
            edit({ retries }),
          )}
        {chat &&
          kind !== "anthropic" &&
          numeric(
            "Temperature",
            p.temperature,
            0,
            1,
            (temperature) => edit({ temperature }),
            "any",
            () => edit({ temperature: null }),
          )}
        {local && (
          <>
            <label>
              Compute
              <select
                value={p.device}
                onChange={(e) =>
                  edit({ device: e.target.value as Profile["device"] })
                }
              >
                <option value="auto">Auto · allow GPU</option>
                <option value="cpu">CPU only</option>
              </select>
            </label>
            {numeric(
              "Model ceiling (MiB)",
              p.model_mib,
              512,
              16384,
              (model_mib) => edit({ model_mib }),
            )}
          </>
        )}
        {chat && (
          <>
            {numeric(
              "USD / 1M input",
              p.input_price,
              0,
              100000,
              (input_price) => edit({ input_price }),
              "any",
              () => edit({ input_price: null }),
            )}
            {numeric(
              "USD / 1M output",
              p.output_price,
              0,
              100000,
              (output_price) => edit({ output_price }),
              "any",
              () => edit({ output_price: null }),
            )}
          </>
        )}
      </div>
      {local && chat && (
        <Tick value={p.cache} set={(cache) => edit({ cache })}>
          Cache local planning and WATSON rankings in memory for five minutes
        </Tick>
      )}
      <p>
        Leave pricing empty for unknown cost. Optional temperature depends on
        model support. Choose where to use a saved model under Routing &amp;
        limits.
      </p>
      <div className="ai-row">
        <button
          className="primary"
          disabled={!existing && others.length !== s.profiles.length}
        >
          Save profile
        </button>
        {existing && (
          <button type="button" onClick={remove}>
            Remove profile
          </button>
        )}
      </div>
    </form>
  );
}

function Routing({ d, save }: Props) {
  const [s, set] = useState(d.settings);
  function edit(p: Partial<Settings>) {
    set({ ...s, ...p });
  }
  function choices(task: string) {
    const available = s.profiles.filter(
      (p) =>
        (task === "embeddings") === (p.capability === "embedding") &&
        (task !== "forge" || p.provider === "ollama"),
    );
    return (
      <label>
        {tasks[task] || "Default provider and model"}
        <select
          value={task ? (s.overrides[task] ?? "") : s.default}
          onChange={(e) => {
            if (!task) return edit({ default: e.target.value });
            const overrides = { ...s.overrides };
            if (e.target.value) overrides[task] = e.target.value;
            else delete overrides[task];
            edit({ overrides });
          }}
        >
          {task && <option value="">Use default if eligible</option>}
          <option value="off">Off · no profile</option>
          {available.map((p) => (
            <option key={id(p)} value={id(p)}>
              {names[p.provider]} · {p.model}{" "}
              {p.provider !== "ollama" ? "(external)" : ""}
            </option>
          ))}
        </select>
      </label>
    );
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save(s);
      }}
    >
      <article>
        <h2>Model routing</h2>
        <Tick value={s.local_only} set={(local_only) => edit({ local_only })}>
          Local-only mode · block all external model requests
        </Tick>
        <p>
          Workflows start with AI off. Choose “Use AI Settings” in a workflow to
          review its model and approve that request. Manual settings remain
          separate.
        </p>
        {choices("")}
        <div className="ai-fields">
          {Object.keys(tasks).map((t) => (
            <div key={t}>
              {["requirements", "reports"].includes(t) ? (
                <strong>{tasks[t]}</strong>
              ) : (
                choices(t)
              )}
              <p>{d.tasks[t]}</p>
            </div>
          ))}
        </div>
        {numeric(
          "Concurrent requests during comparisons",
          s.concurrency,
          1,
          3,
          (concurrency) => edit({ concurrency }),
        )}
        <p>
          Ordinary runs share one inference slot. Extra slots can increase
          memory use.
        </p>
      </article>
      <article>
        <h2>Daily external limits</h2>
        <p>
          Resets at midnight UTC. A blank field leaves that limit open. Zero
          blocks external requests, including discovery. We reserve capacity
          before sending and keep it when usage is missing.
        </p>
        <div className="ai-fields">
          {numeric(
            "Requests",
            s.requests,
            0,
            100000,
            (requests) => edit({ requests }),
            "1",
            () => edit({ requests: null }),
          )}
          {numeric(
            "Total tokens",
            s.tokens,
            0,
            1e9,
            (tokens) => edit({ tokens }),
            "1",
            () => edit({ tokens: null }),
          )}
          {numeric(
            "Estimated USD",
            s.usd,
            0,
            100000,
            (usd) => edit({ usd }),
            "any",
            () => edit({ usd: null }),
          )}
        </div>
        <p>
          A spending limit requires prices for both input and output. Estimates
          exclude provider surcharges.
        </p>
        <button className="primary">Save routing &amp; limits</button>
      </article>
    </form>
  );
}

type Row = {
  at: string;
  provider: string;
  model: string;
  task: string;
  status: string;
  input_tokens: number | null;
  output_tokens: number | null;
  latency_ms: number;
  estimate: number | null;
  cached: number;
};
type Ledger = {
  today: { requests: number; tokens: number; usd: number; unknown: number };
  trend: {
    day: string;
    successes: number;
    failures: number;
    cached: number;
    inputs: number | null;
    outputs: number | null;
    estimated: number | null;
    unknown: number;
    requests: number;
  }[];
  rows: Row[];
};
function Usage() {
  const [u, show] = useState<Ledger>(),
    [error, say] = useState("");
  function read() {
    say("");
    api<Ledger>("/models/usage")
      .then(show)
      .catch((e) => say(String(e)));
  }
  useEffect(read, []);
  return (
    <>
      <article>
        <div className="ai-row">
          <h2>External budget today</h2>
          <button onClick={read}>Refresh usage</button>
        </div>
        <p role="status">{error}</p>
        {u && (
          <div className="ai-fields">
            <strong>{u.today.requests} requests</strong>
            <strong>{u.today.tokens} tokens held or used</strong>
            <strong>
              {u.today.unknown ? "Unknown" : money(u.today.usd)} held or
              estimated
            </strong>
          </div>
        )}
        <p>
          Budget reservations include pending and unmeasured requests. The
          history below shows provider-reported tokens, measured request time
          and estimates based on saved prices.
        </p>
      </article>
      <article>
        <h2>Activity by day · UTC</h2>
        {!u?.trend.length ? (
          <p>No recorded requests yet.</p>
        ) : (
          u.trend.map((t) => (
            <div key={t.day} className="ai-log">
              <strong>{t.day}</strong>
              <meter
                aria-label={t.day + " requests"}
                min="0"
                max={Math.max(...u.trend.map((x) => x.requests))}
                value={t.requests}
              />
              <span>
                {t.requests} events · {t.successes} successful · {t.failures}{" "}
                failed or cancelled · {t.cached} cached
              </span>
              <span>
                {t.inputs ?? "?"} in / {t.outputs ?? "?"} out reported ·{" "}
                {t.unknown ? "Unknown" : money(t.estimated)}
              </span>
            </div>
          ))
        )}
      </article>
      <article>
        <h2>Recent activity</h2>
        <p>
          Last 100 events. Success means a catalog, vector or structured reply
          was received. Evidence validation happens separately.
        </p>
        {u?.rows.map((r, i) => (
          <div key={i} className="ai-log">
            <strong>
              {names[r.provider]} · {r.model}
            </strong>
            <span>
              {r.task} · {new Date(r.at).toLocaleString()}
            </span>
            <span
              className={["ok", "cached"].includes(r.status) ? "pass" : "warn"}
            >
              {r.status} · {r.latency_ms} ms
            </span>
            <span>
              {r.input_tokens ?? "?"} in / {r.output_tokens ?? "?"} out ·{" "}
              {money(r.estimate)}
            </span>
          </div>
        ))}
      </article>
    </>
  );
}

type Source = {
  audit: string;
  investigation: string;
  at: string;
  count: number;
};
type Result = {
  provider: string;
  model: string;
  valid: boolean;
  structured: boolean;
  claims: number;
  supported: number;
  latency_ms: number | null;
  input: number | null;
  output: number | null;
  estimate: number | null;
  error: string;
  cached: boolean;
  attempts: number;
};
function Compare({ d }: { d: Dashboard }) {
  const [sources, list] = useState<Source[]>([]),
    [selected, pick] = useState(""),
    [profiles, choose] = useState<string[]>([]),
    [result, show] = useState<Result[]>([]),
    [error, say] = useState(""),
    [approved, approve] = useState(false),
    [external, allow] = useState(false),
    [multiple, permit] = useState(false),
    [run, busy] = useState("");
  const options = d.settings.profiles.filter((p) => p.capability === "chat");
  const source = sources.find((s) => s.investigation === selected);
  const cloud = profiles.filter((k) => !k.startsWith("ollama/")).length;
  function reset() {
    approve(false);
    allow(false);
    permit(false);
  }
  useEffect(() => {
    api<Source[]>("/models/investigations")
      .then(list)
      .catch((e) => say(String(e)));
  }, []);
  async function compare() {
    if (!source) return;
    const id = crypto.randomUUID().replaceAll("-", "");
    busy(id);
    show([]);
    say("");
    reset();
    try {
      show(
        await api<Result[]>("/models/compare", {
          id,
          audit: source.audit,
          investigation: selected,
          profiles,
          review: d.review,
          approved,
          external,
          multiple,
        }),
      );
    } catch (e) {
      say(String(e));
    } finally {
      busy("");
    }
  }
  return (
    <>
      <article>
        <h2>Compare WATSON responses</h2>
        <p>
          Choose a saved investigation with observed failures and two to four
          chat profiles. This leaves the investigation unchanged.
        </p>
        <fieldset disabled={!!run}>
          <label>
            Investigation
            <select
              value={selected}
              onChange={(e) => {
                pick(e.target.value);
                reset();
                show([]);
              }}
            >
              <option value="">
                {sources.length
                  ? "Choose evidence"
                  : "No eligible investigations"}
              </option>
              {sources.map((s) => (
                <option key={s.investigation} value={s.investigation}>
                  {new Date(s.at).toLocaleString()} · {s.audit.slice(0, 8)} /{" "}
                  {s.investigation.slice(0, 8)} · {s.count} observations
                </option>
              ))}
            </select>
          </label>
          {options.length < 2 && (
            <p>Save at least two chat profiles in Providers.</p>
          )}
          {options.map((p) => (
            <Tick
              key={id(p)}
              value={profiles.includes(id(p))}
              set={(v) => {
                choose(
                  v
                    ? [...profiles, id(p)]
                    : profiles.filter((x) => x !== id(p)),
                );
                reset();
                show([]);
              }}
            >
              {names[p.provider]} · {p.model} ·{" "}
              {p.provider === "ollama" ? "Local" : "External"} ·{" "}
              {d.providers[p.provider].endpoint} · up to {1 + p.retries}{" "}
              requests
            </Tick>
          ))}
          <p>
            Each model receives {d.tasks.watson.toLowerCase()}. Context limits
            may reduce the observations included. No logs, source excerpts or
            prior answers are sent.
          </p>
          <Tick value={approved} set={approve}>
            I am authorised to share this investigation with the selected
            models.
          </Tick>
          {cloud > 0 &&
            (d.settings.local_only ? (
              <p className="warn">Local-only mode blocks this selection.</p>
            ) : (
              <Tick value={external} set={allow}>
                Approve external transmission and potential fees.
              </Tick>
            ))}
          {cloud > 1 && (
            <Tick value={multiple} set={permit}>
              Approve multiple external requests across these selections.
            </Tick>
          )}
          <button
            disabled={
              !source ||
              profiles.length < 2 ||
              profiles.length > 4 ||
              !approved ||
              (cloud > 0 && (d.settings.local_only || !external)) ||
              (cloud > 1 && !multiple)
            }
            onClick={compare}
            className="primary"
          >
            Compare models
          </button>
        </fieldset>
        {run && (
          <button
            onClick={() =>
              api("/models/compare/" + run + "/cancel", {}).catch((e) =>
                say(String(e)),
              )
            }
          >
            Cancel comparison
          </button>
        )}
        <p role="status">
          {error ||
            (run
              ? "Comparing… Requests already sent may still incur charges."
              : "")}
        </p>
      </article>
      {result.length > 0 && (
        <article>
          <h2>Evidence review</h2>
          <p>
            These checks measure format and evidence support. No independent
            reference answers are available to measure accuracy.
          </p>
          {result.map((r) => (
            <div key={r.provider + r.model} className="ai-log">
              <strong>
                {names[r.provider]} · {r.model}
              </strong>
              <span>
                {r.error ||
                  (r.valid
                    ? r.claims
                      ? "Valid"
                      : "Abstained"
                    : "Unsupported answer")}{" "}
                · {r.structured ? "Schema valid" : "No compliant reply"}
              </span>
              <span>
                {r.supported} / {r.claims} supported ·{" "}
                {r.cached ? "Cached" : r.attempts + " attempts"} ·{" "}
                {r.latency_ms ?? "?"} ms
              </span>
              <span>
                {r.input ?? "?"} in / {r.output ?? "?"} out ·{" "}
                {money(r.estimate)} estimated
              </span>
            </div>
          ))}
        </article>
      )}
    </>
  );
}
const panels = ["Providers", "Routing & limits", "Usage", "Compare"];
export default function ModelSettings() {
  const [d, replace] = useState<Dashboard>(),
    [page, go] = useState(0),
    [notice, say] = useState(""),
    [pending, wait] = useState(false);
  useEffect(() => {
    api<Dashboard>("/models")
      .then(replace)
      .catch((e) => say(String(e)));
  }, []);
  async function save(s: Settings) {
    wait(true);
    say("");
    try {
      replace(await api<Dashboard>("/models/settings", s));
      say("Settings saved.");
    } catch (e) {
      say(String(e));
    } finally {
      wait(false);
    }
  }
  const s = d?.settings;
  const active = s?.profiles.find(
    (p) => id(p) === s.default && (!s.local_only || p.provider === "ollama"),
  );
  return (
    <main className="ai">
      <div className="ai-row">
        <h1>AI Settings</h1>
        <span className="ai-badge">
          <ShieldCheck size={16} />
          {!s
            ? "Loading"
            : s.local_only
              ? "Local only"
              : "External access by approval"}
        </span>
      </div>
      <p>
        Default ·{" "}
        {active
          ? names[active.provider] + " / " + active.model
          : "Deterministic"}{" "}
        · {s?.profiles.length ?? 0} saved profiles
      </p>
      <div className="ai-row ai-tabs">
        {[Server, SlidersHorizontal, Activity, GitCompareArrows].map(
          (Icon, i) => (
            <button
              key={i}
              aria-pressed={i === page}
              onClick={() => {
                say("");
                go(i);
              }}
            >
              <Icon size={16} />
              {panels[i]}
            </button>
          ),
        )}
      </div>
      <p className="ai-notice" role="status">
        {notice}
      </p>
      {d && (
        <fieldset disabled={pending}>
          {page === 0 ? (
            <ProviderPanel {...{ d, save, replace }} />
          ) : page === 1 ? (
            <Routing {...{ d, save }} />
          ) : page === 2 ? (
            <Usage />
          ) : (
            <Compare d={d} />
          )}
        </fieldset>
      )}
    </main>
  );
}
