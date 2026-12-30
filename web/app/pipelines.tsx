"use client";
import { useState, useEffect, useRef } from "react";
import { UploadCloud, ArrowRight, Plus, Workflow } from "lucide-react";
import PipelineReport, { type Report, type Meta } from "./pipeline-report";
import "./pipelines.css";

type Saved = { id: number; report: Report };
const base = "/api/investigations";
async function query<T>(route: string, body?: string | File): Promise<T> {
  const response = await fetch(
    base + route,
    body
      ? { method: "POST", headers: { "X-Aftercode": "local" }, body }
      : { cache: "no-store" },
  );
  const result = await response.json();
  if (!response.ok)
    throw Error(result.detail || "Could not load investigation.");
  return result;
}
export default function Pipelines() {
  const [history, setHistory] = useState<Meta[]>([]),
    [more, setMore] = useState(false),
    [saved, show] = useState<Saved>(),
    [busy, setBusy] = useState("Loading history…"),
    [error, setError] = useState(""),
    [text, paste] = useState(""),
    [file, choose] = useState<File>(),
    [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    let active = true;
    query<Meta[]>("")
      .then((items) => {
        if (active) {
          setHistory(items);
          setMore(items.length === 30);
        }
      })
      .catch((e) => {
        if (active) setError(String(e));
      })
      .finally(() => {
        if (active) setBusy("");
      });
    return () => {
      active = false;
    };
  }, []);
  function accept(f?: File) {
    setDrag(false);
    if (!f || busy) return;
    if (!/\.(txt|log|zip)$/i.test(f.name) || f.size > 2097152 || !f.size) {
      setError("Choose a non-empty .log, .txt or .zip file up to 2 MiB.");
      choose(undefined);
      return;
    }
    setError("");
    choose(f);
  }
  async function run(action: "import" | "open" | "more", id?: number) {
    setError("");
    setBusy(action === "import" ? "Analyzing locally…" : "Loading…");
    try {
      if (action === "more") {
        const items = await query<Meta[]>("?before=" + id);
        setHistory([...history, ...items]);
        setMore(items.length === 30);
        return;
      }
      if (action === "import" && !file && new Blob([text]).size > 2097152)
        throw Error("Log exceeds 2 MiB.");
      const result = await query<Saved>(
        action === "open" ? "/" + id : "",
        action === "import" ? (file ?? text) : undefined,
      );
      if (action === "import") {
        const { created_at, summary, status } = result.report;
        setHistory([
          { id: result.id, created_at, summary, status },
          ...history,
        ]);
        paste("");
        choose(undefined);
      }
      show(result);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy("");
    }
  }
  return (
    <main className="orbit">
      <aside>
        <button
          className="primary"
          disabled={!!busy}
          onClick={() => {
            show(undefined);
            setError("");
          }}
        >
          <Plus size={16} />
          New investigation
        </button>
        <h4>INVESTIGATIONS</h4>
        <div className="archive">
          {history.map((item) => (
            <button
              key={item.id}
              disabled={!!busy}
              aria-pressed={saved?.id === item.id}
              onClick={() => run("open", item.id)}
            >
              <small className={item.status}>
                #{item.id} · {item.status}
              </small>
              {item.summary}
              <time>{new Date(item.created_at).toLocaleString()}</time>
            </button>
          ))}
          {!history.length && !busy && (
            <p>Imported reports will appear here.</p>
          )}
          {more && (
            <button
              disabled={!!busy}
              onClick={() => run("more", history[history.length - 1].id)}
            >
              Load older reports
            </button>
          )}
        </div>
      </aside>
      <article aria-busy={!!busy}>
        <h4>WORKSPACE　/　ORBIT</h4>
        <section>
          <h1>Pipelines</h1>
          <Workflow color="var(--accent)" />
        </section>
        {error && <p role="alert">{error}</p>}
        {busy && <p role="status">{busy}</p>}
        {saved ? (
          <PipelineReport report={saved.report} key={saved.id} />
        ) : (
          <>
            <p>Investigate a build, test or deployment failure from its log.</p>
            <div className="importBox">
              <input
                hidden
                ref={input}
                type="file"
                accept=".txt,.log,.zip"
                onChange={(e) => {
                  accept(e.target.files?.[0]);
                  e.target.value = "";
                }}
              />
              <button
                className={"drop " + (drag ? "over" : "")}
                disabled={!!busy}
                onClick={() => input.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDrag(true);
                }}
                onDragLeave={() => setDrag(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  accept(e.dataTransfer.files[0]);
                }}
              >
                <UploadCloud size={28} />
                {file ? file.name : "Drop a log here or choose a file"}
                <small>
                  {file
                    ? file.size + " bytes · Click to replace"
                    : ".log · .txt · GitHub Actions .zip · 2 MiB max"}
                </small>
              </button>
              {file ? (
                <button disabled={!!busy} onClick={() => choose(undefined)}>
                  Remove file
                </button>
              ) : (
                <>
                  <label htmlFor="paste">Or paste terminal output</label>
                  <textarea
                    id="paste"
                    onPaste={(e) => {
                      const data = e.clipboardData.getData("text/plain");
                      const box = e.currentTarget;
                      const value =
                        text.slice(0, box.selectionStart) +
                        data +
                        text.slice(box.selectionEnd);
                      // Large multiline pastes can stall native text layout. Stage locally as an upload.
                      if (
                        value.length > 32768 ||
                        value.split("\n", 1001).length > 1000
                      ) {
                        e.preventDefault();
                        accept(
                          new File([value], "pasted-output.log", {
                            type: "text/plain",
                          }),
                        );
                      }
                    }}
                    spellCheck={false}
                    autoComplete="off"
                    disabled={!!busy}
                    placeholder="Paste build or deployment logs here…"
                    value={text}
                    onChange={(e) => paste(e.target.value)}
                  />
                </>
              )}
              <p>
                Reports and searchable logs are saved locally after automatic
                redaction. Remove sensitive data before importing. Custom
                secrets may go undetected.
              </p>
              <section>
                <small>UTF-8 · Up to 20,000 lines</small>
                <button
                  className="primary"
                  disabled={!!busy || (!file && !text.trim())}
                  onClick={() => run("import")}
                >
                  Analyze log <ArrowRight size={15} />
                </button>
              </section>
            </div>
          </>
        )}
        <footer>Local analysis · No commands executed · No external AI</footer>
      </article>
    </main>
  );
}
