"use client";
import { useState, useEffect } from "react";
import {
  ScanEye,
  Smartphone,
  Tablet,
  Laptop,
  Monitor,
  Play,
} from "lucide-react";
import { request, type Definition } from "./scout-types";
import Results, { type Report } from "./pixel-results";
import "./pixel.css";

const presets = [
  ["Mobile", 390, 844, Smartphone],
  ["Tablet", 820, 1180, Tablet],
  ["Laptop", 1366, 768, Laptop],
  ["Desktop", 1440, 900, Monitor],
] as const;
type History = { history: Report[]; active: string[] };
export async function pixel<T>(path = "", data?: unknown): Promise<T> {
  const res = await fetch(
    "/api/pixel" + path,
    data
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Aftercode": "local",
          },
          body: JSON.stringify(data),
        }
      : { cache: "no-store" },
  );
  if (!res.ok)
    throw Error((await res.json()).detail || "Visual service unavailable");
  return res.json();
}
function regions(input: string) {
  if (!input.trim()) return [];
  return input.split(";").map((row) => {
    if (!/^\s*\d+(\s*,\s*\d+){3}\s*$/.test(row))
      throw Error("Use x,y,width,height for each region");
    const [x, y, width, height] = row.split(",").map(Number);
    return { x, y, width, height };
  });
}
export default function Pixel() {
  const [url, setUrl] = useState(""),
    [devices, setDevices] = useState(
      presets.map((p, i) => ({
        width: Number(p[1]),
        height: Number(p[2]),
        enabled: i === 0 || i === 3,
      })),
    ),
    [library, setLibrary] = useState<Definition[]>([]),
    [chosen, choose] = useState(""),
    [approved, approve] = useState(false),
    [repeat, allow] = useState(false),
    [history, setHistory] = useState<Report[]>([]),
    [report, show] = useState<Report>(),
    [key, watch] = useState(""),
    [error, say] = useState(""),
    [busy, lock] = useState(""),
    [ignore, mask] = useState(""),
    [ignored, accept] = useState(false);
  const flow = library.find((d) => String(d.id) === chosen)?.scenario;
  const double = flow?.steps.some((s) => s.action === "double");
  const selected = devices
    .filter((d) => d.enabled)
    .map(({ width, height }) => ({ width, height }));
  function refresh() {
    pixel<History>()
      .then((r) => setHistory(r.history))
      .catch((e) => say(String(e)));
  }
  useEffect(() => {
    request<Definition[]>("/library")
      .then(setLibrary)
      .catch((e) => say(String(e)));
    pixel<History>()
      .then((r) => {
        setHistory(r.history);
        if (r.active.length || r.history.length)
          watch(r.active.at(-1) ?? r.history[0].id);
      })
      .catch((e) => say(String(e)));
  }, []);
  useEffect(() => {
    if (!key) return;
    let stopped = false,
      timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const r = await pixel<Report>("/" + key);
        if (stopped) return;
        if (r.status === "Running") {
          lock("Captured " + r.completed + " / " + r.total + " viewports");
          timer = setTimeout(poll, 550);
          return;
        }
        show(r);
        refresh();
      } catch (e) {
        if (!stopped) say(String(e));
      }
      if (!stopped) {
        lock("");
        watch("");
      }
    }
    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [key]);
  function change(i: number, patch: Partial<(typeof devices)[number]>) {
    setDevices(devices.map((d, n) => (i === n ? { ...d, ...patch } : d)));
    approve(false);
    allow(false);
    accept(false);
  }
  return (
    <main className="pixel">
      <div className="px-head">
        <div>
          <h4>PIXEL &nbsp; / &nbsp; BROWSER LAB</h4>
          <h1>Visual Testing</h1>
        </div>
        <select
          aria-label="Capture history"
          value={report?.id || ""}
          disabled={!!busy}
          onChange={(e) => {
            watch(e.target.value);
            say("");
          }}
        >
          <option value="" disabled>
            Capture history
          </option>
          {history.map((h) => (
            <option key={h.id} value={h.id}>
              {new Date(h.started).toLocaleString()} · {h.url}
            </option>
          ))}
        </select>
      </div>
      <form
        className="px-card"
        onSubmit={async (e) => {
          e.preventDefault();
          say("");
          lock("Queueing capture");
          try {
            const data = Object.fromEntries(new FormData(e.currentTarget));
            const r = await pixel<{ id: string }>("", {
              url: flow?.url || url,
              devices: selected,
              scenario: flow ?? null,
              approved,
              repeat,
              threshold: Number(data.threshold),
              tolerance: Number(data.tolerance),
              fit: !!data.fit,
              target: data.target,
              expected: data.expected,
              ignore: regions(ignore),
              ignore_approved: ignored,
            });
            watch(r.id);
            show(undefined);
          } catch (e) {
            say(String(e));
            lock("");
          }
        }}
      >
        <fieldset disabled={!!busy}>
          <div className="px-line">
            <label>
              Authorised local or staging URL
              <input
                type="url"
                required
                placeholder="http://localhost:3000"
                value={flow?.url ?? url}
                disabled={!!flow}
                onChange={(e) => {
                  setUrl(e.target.value);
                  accept(false);
                }}
              />
            </label>
            <label>
              Capture after
              <select
                value={chosen}
                onChange={(e) => {
                  choose(e.target.value);
                  accept(false);
                  approve(false);
                  allow(false);
                }}
              >
                <option value="">Page load · read only</option>
                {library.map((d) => (
                  <option value={d.id} key={d.id}>
                    {d.scenario.name}
                  </option>
                ))}
              </select>
            </label>
            <button
              className="primary"
              disabled={
                !selected.length ||
                (!!flow && !approved) ||
                (double && !repeat) ||
                (!!ignore.trim() && !ignored)
              }
            >
              <Play size={15} />
              Run visual audit
            </button>
          </div>
          {flow && (
            <div className="px-review">
              <strong>SCOUT / TESLA · {flow.name}</strong>
              <ol>
                {flow.steps.map((s, i) => (
                  <li key={i}>
                    {[s.action, s.by, s.role, s.target, s.value]
                      .filter(Boolean)
                      .join(" · ")}
                  </li>
                ))}
              </ol>
              <label>
                <input
                  type="checkbox"
                  checked={approved}
                  onChange={(e) => approve(e.target.checked)}
                />
                I approve these actions on disposable data in {selected.length}{" "}
                viewports.
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={repeat}
                  onChange={(e) => {
                    allow(e.target.checked);
                    approve(false);
                  }}
                />
                {double
                  ? "Allow the listed double clicks"
                  : "Replay the sequence twice in each viewport"}
              </label>
            </div>
          )}
          <div className="px-grid">
            {presets.map(([name, , , Icon], i) => (
              <div
                className="px-device"
                key={name}
                data-on={devices[i].enabled}
              >
                <label>
                  <Icon size={16} />
                  {name}
                  <input
                    type="checkbox"
                    checked={devices[i].enabled}
                    onChange={(e) => change(i, { enabled: e.target.checked })}
                  />
                </label>
                <div>
                  {(["width", "height"] as const).map((k) => (
                    <input
                      key={k}
                      aria-label={name + " " + k}
                      type="number"
                      min={k === "width" ? 280 : 300}
                      max={k === "width" ? 2048 : 1440}
                      required
                      disabled={!devices[i].enabled}
                      value={devices[i][k] || ""}
                      onChange={(e) =>
                        change(i, { [k]: Number(e.target.value) })
                      }
                    />
                  ))}
                </div>
              </div>
            ))}
          </div>
          <details>
            <summary>Change budget, ignored regions &amp; expectations</summary>
            <div className="px-line">
              <label>
                Max changed pixels (%)
                <input
                  type="number"
                  name="threshold"
                  min="0"
                  max="99.999"
                  step="any"
                  defaultValue="0.1"
                  required
                />
              </label>
              <label>
                RGB tolerance (0–254)
                <input
                  type="number"
                  name="tolerance"
                  min="0"
                  max="254"
                  defaultValue="12"
                  required
                />
              </label>
              <label>
                Ignore rectangles in CSS px
                <input
                  value={ignore}
                  onChange={(e) => {
                    mask(e.target.value);
                    accept(false);
                  }}
                  placeholder="x,y,width,height; …"
                />
              </label>
            </div>
            {ignore.trim() && (
              <label>
                <input
                  type="checkbox"
                  checked={ignored}
                  onChange={(e) => accept(e.target.checked)}
                />
                Approve these exclusions for every selected viewport.
                Screenshots retain these pixels.
              </label>
            )}
            <div className="px-line">
              <label>
                Nexus element ID or test ID
                <input name="target" placeholder="Optional" />
              </label>
              <label>
                Expected final text
                <input name="expected" placeholder="Exact visible value" />
              </label>
            </div>
            <label>
              <input name="fit" type="checkbox" />
              Require the page to fit horizontally at every size
            </label>
          </details>
          <p>
            Use disposable data only. Screenshots are stored locally. Mark
            sensitive regions with data-private.
          </p>
        </fieldset>
      </form>
      {error && <p role="alert">{error}</p>}
      {busy ? (
        <div className="empty" role="status">
          {busy}…
        </div>
      ) : report ? (
        <Results
          key={report.id}
          report={report}
          approve={async (d) => {
            say("");
            try {
              await pixel("/" + report.id + "/" + d + "/approve", {});
              watch(report.id);
            } catch (e) {
              say(String(e));
            }
          }}
        />
      ) : (
        <div className="empty">
          <ScanEye size={30} />
          <h2>Start with a page capture</h2>Inspect each viewport, then approve
          a reference to track visual changes.
        </div>
      )}
    </main>
  );
}
