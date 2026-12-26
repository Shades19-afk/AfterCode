import { useState } from "react";
import {
  Check,
  Copy,
  Search,
  ArrowDownToLine,
  ChevronRight,
} from "lucide-react";

type Line = { part: number; number: number; time: string | null; text: string };
type Finding = {
  id: string;
  rule: string;
  role: "primary" | "secondary" | "warning" | "termination" | "insufficient";
  severity: "warning" | "error";
  stage: string;
  title: string;
  technical: string;
  cause: string;
  file: string | null;
  line: number | null;
  evidence: Line[];
  occurrences: number;
  solution: string;
  verify: string;
  confidence: string;
  justification: string;
  related: string[];
};
export type Meta = {
  id: number;
  created_at: string;
  status: "failed" | "success" | "inconclusive";
  summary: string;
};
export type Report = Omit<Meta, "id"> & {
  stages: { name: string; status: string }[];
  findings: Finding[];
  lines: Line[];
};
const ref = (line: Line) => line.part + " · L" + line.number;
const location = (f: Finding) => f.file + (f.line ? ":" + f.line : "");
const labels = {
  primary: "Probable primary failure",
  secondary: "Secondary failure",
  warning: "Warning",
  termination: "Termination",
  insufficient: "Insufficient evidence",
};
function markdown(r: Report) {
  const rows = [
    "# ORBIT — " + r.summary,
    r.created_at + " · " + r.status,
    "## Stages",
    ...r.stages.map((s) => "- " + s.name + " — " + s.status),
  ];
  for (const f of r.findings) {
    rows.push(
      "## " + f.id + " — " + f.title,
      [f.rule, f.stage, f.severity, labels[f.role]].join(" · "),
      f.technical,
      f.cause,
      "Confidence — " + f.confidence + ". " + f.justification,
      "### Evidence (" + f.occurrences + " occurrences)",
      ...(f.file ? ["    " + location(f)] : []),
      ...f.evidence.map(
        (e) => "    " + ref(e) + "  " + (e.time ?? "") + "  " + e.text,
      ),
      "### Recommended solution",
      f.solution,
      "### Verification",
      f.verify,
    );
    if (f.related.length) rows.push("Related — " + f.related.join(", "));
  }
  return rows.join("\n\n");
}
function download(r: Report, format: "json" | "md") {
  const url = URL.createObjectURL(
    new Blob([format === "json" ? JSON.stringify(r, null, 2) : markdown(r)], {
      type: format === "json" ? "application/json" : "text/markdown",
    }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = "aftercode-orbit." + format;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
function Solution({ f }: { f: Finding }) {
  const [message, set] = useState("");
  return (
    <div className="solution">
      <section>
        <h3>Recommended solution</h3>
        <button
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(
                f.solution + "\n\nVerify: " + f.verify,
              );
              set("Copied");
            } catch {
              set("Clipboard unavailable. Select the text below.");
            }
          }}
        >
          {message === "Copied" ? <Check size={14} /> : <Copy size={14} />}Copy
          solution
        </button>
      </section>
      <small role="status">{message}</small>
      <p>{f.solution}</p>
      <h3>How to verify</h3>
      <p>{f.verify}</p>
    </div>
  );
}
function Viewer({ lines }: { lines: Line[] }) {
  const [query, search] = useState(""),
    [page, setPage] = useState(0);
  const results = lines.filter((l) =>
    l.text.toLowerCase().includes(query.toLowerCase()),
  );
  const start = page * 100;
  return (
    <div className="viewer">
      <section>
        <h2>Redacted log</h2>
        <small>
          {results.length} of {lines.length} lines
        </small>
      </section>
      <label className="search">
        <Search size={16} />
        <input
          type="search"
          aria-label="Search log"
          placeholder="Search log…"
          value={query}
          onChange={(e) => {
            search(e.target.value);
            setPage(0);
          }}
        />
      </label>
      <div
        className="terminal"
        tabIndex={0}
        role="region"
        aria-label="Log lines"
        key={page + query}
      >
        {results.slice(start, start + 100).map((l) => (
          <code key={ref(l)}>
            <span>{ref(l)}</span>
            <span>
              {l.time && <time>{l.time} </time>}
              {l.text}
            </span>
          </code>
        ))}
        {!results.length && <p>No matching lines.</p>}
      </div>
      {results.length > 100 && (
        <section>
          <button disabled={!page} onClick={() => setPage(page - 1)}>
            Previous
          </button>
          <small>
            {start + 1}–{Math.min(start + 100, results.length)}
          </small>
          <button
            disabled={start + 100 >= results.length}
            onClick={() => setPage(page + 1)}
          >
            Next
          </button>
        </section>
      )}
    </div>
  );
}
export default function PipelineReport({ report: r }: { report: Report }) {
  const [tech, mode] = useState(false),
    [filter, severity] = useState("all");
  const primary = r.findings.find((f) => f.role === "primary");
  const shown = r.findings.filter(
    (f) => filter === "all" || f.severity === filter,
  );
  return (
    <>
      <div className={"verdict " + r.status}>
        <section>
          <small>
            {primary ? "PROBABLE ROOT CAUSE" : "INVESTIGATION RESULT"}
          </small>
          <b>{r.status}</b>
        </section>
        <h2>{r.summary}</h2>
        {primary ? (
          <p>{tech ? primary.technical : primary.cause}</p>
        ) : (
          r.status !== "success" && (
            <p>
              Include the first error from the failed step and the lines
              immediately before it.
            </p>
          )
        )}
        <section>
          <small>{new Date(r.created_at).toLocaleString()}</small>
          {(["json", "md"] as const).map((fmt) => (
            <button key={fmt} onClick={() => download(r, fmt)}>
              <ArrowDownToLine size={14} />
              {fmt === "json" ? "JSON" : "Markdown"}
            </button>
          ))}
        </section>
      </div>
      {r.stages.length > 0 && (
        <div className="stages" aria-label="Observed stages">
          {r.stages.map((s, i) => (
            <div key={s.name}>
              {i > 0 && <ChevronRight size={14} />}
              <span className={s.status}>
                {s.name} · {s.status}
              </span>
            </div>
          ))}
        </div>
      )}
      <section className="tools">
        <h2>Findings · {shown.length}</h2>
        <select
          aria-label="Explanation mode"
          value={tech ? "technical" : "simple"}
          onChange={(e) => mode(e.target.value === "technical")}
        >
          <option value="simple">Beginner</option>
          <option value="technical">Technical</option>
        </select>
        <select
          aria-label="Severity"
          value={filter}
          onChange={(e) => severity(e.target.value)}
        >
          <option value="all">All severities</option>
          <option value="error">Errors</option>
          <option value="warning">Warnings</option>
        </select>
      </section>
      {!shown.length && (
        <p>
          {r.findings.length
            ? "No findings match this filter."
            : "No diagnostic signatures matched."}
        </p>
      )}
      {shown.map((f) => (
        <details className="finding" key={f.id} open={f === primary}>
          <summary>
            <b className={f.severity === "error" ? "error" : "warn"}>
              {f.severity}
            </b>
            <span>
              {f.title}
              <code>
                {labels[f.role]} · {f.stage} · {f.id}
              </code>
            </span>
            <ChevronRight size={16} />
          </summary>
          <div className="body">
            {tech && (
              <>
                <small>{f.rule}</small>
                <p>{f.technical}</p>
              </>
            )}
            <p>{f.cause}</p>
            {f.file && <code>{location(f)}</code>}
            <p>
              Confidence · {f.confidence} — {f.justification}
            </p>
            {f.related.length > 0 && (
              <p>Related signals · {f.related.join(", ")}</p>
            )}
            <details className="proof">
              <summary>
                Evidence · {f.occurrences}{" "}
                {f.occurrences === 1 ? "match" : "matches"}
                <ChevronRight size={14} />
              </summary>
              {f.evidence.map((e) => (
                <code key={ref(e)}>
                  {ref(e)}　{e.text}
                </code>
              ))}
            </details>
            <Solution f={f} />
          </div>
        </details>
      ))}
      <Viewer lines={r.lines} />
    </>
  );
}
