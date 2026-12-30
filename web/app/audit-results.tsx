import { useState, useEffect } from "react";
import { Download, ExternalLink, GitCompareArrows, Link2 } from "lucide-react";
import { download } from "./scout-types";
type Finding = {
  atlas_id?: string;
  fingerprint: string;
  module: string;
  profile: string;
  phase: string;
  title: string;
  level: string;
  code: string;
  detail: string;
  location: string;
  advice: string;
  capture?: string;
};
type Area = {
  module: string;
  profile: string;
  phase: string;
  duration: number;
  status: string;
  note: string;
  reference?: string;
  evidence: string[];
  findings: Finding[];
  drafts?: {
    kind: string;
    profile: string;
    actions: string[];
    review: boolean;
  }[];
};
const groups = ["new", "recurring", "absent", "unverified"] as const;
const states = ["tested", "skipped", "unsupported", "inconclusive"];
type Comparison = { before: string } & Record<
  (typeof groups)[number],
  Finding[]
>;
export type Report = {
  investigations?: import("./watson").Investigation[];
  mission?: import("./mission").MissionData;
  id: string;
  scope: string;
  started: string;
  duration: number;
  mode: string;
  project: number | null;
  target: string | null;
  seconds: number;
  status: string;
  areas: Area[];
  previous: string[];
  comparison?: Comparison;
  links: { reason: string; from: string; to: string }[];
};
function describe(a: Area) {
  return [a.module, a.profile, a.phase].filter(Boolean).join(" · ");
}
function title(f: Finding) {
  return f.module + " · " + f.title + " · " + f.fingerprint.slice(0, 9);
}
function markdown(r: Report) {
  const lines = [
    "# AfterCode audit · " + r.status,
    r.mode + " · " + r.started + " · " + r.duration + " ms · " + r.scope,
    "Tested means a probe ran. Warnings and possible links require review.",
  ];
  for (const a of r.areas) {
    lines.push(
      "## " + describe(a) + " · " + a.status,
      a.note,
      a.duration + " ms",
      ...a.evidence.map((e) => "- " + e),
    );
    if (a.reference) lines.push("Local evidence " + a.reference);
    for (const d of a.drafts ?? [])
      lines.push(
        "Draft only · " +
          d.profile +
          " · " +
          d.kind +
          " · " +
          d.actions.join(" → "),
      );
    for (const f of a.findings)
      lines.push(
        "### " + f.level + " · " + title(f),
        [f.location, f.detail.replace(/ · box $/, "")]
          .filter(Boolean)
          .join(" · "),
        f.capture ? "Marked capture " + f.capture : "",
        f.advice,
      );
  }
  lines.push(
    "## Possible relationships",
    ...r.links.map(
      (l) => l.reason + " · " + l.from.slice(0, 9) + " ↔ " + l.to.slice(0, 9),
    ),
  );
  if (r.comparison) {
    lines.push("## Compared with " + r.comparison.before);
    for (const k of groups)
      lines.push("### " + k, ...r.comparison[k].map(title));
  }
  return lines.filter(Boolean).join("\n\n");
}

function FindingRow({
  f,
  r,
  busy,
  investigate,
}: {
  f: Finding;
  r: Report;
  busy: boolean;
  investigate: (id: string) => void;
}) {
  const [open, setOpen] = useState(false);
  return (
    <details
      className="issue"
      id={"f-" + f.fingerprint}
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary>
        <span data-status={f.level}>{f.level}</span>
        <strong>{f.title}</strong>
        <small>
          {f.module} {f.profile}
        </small>
      </summary>
      {open && !busy && <Issue f={f} r={r} investigate={investigate} />}
      {open && busy && <p>{f.detail}</p>}
      {open && f.capture && (
        <a href={f.capture} target="_blank" rel="noreferrer">
          Open marked capture <ExternalLink size={14} />
        </a>
      )}
    </details>
  );
}

function Issue({
  f,
  r,
  investigate,
}: {
  f: Finding;
  r: Report;
  investigate: (id: string) => void;
}) {
  const [message, notify] = useState("");
  const area = r.areas.find((a) => a.findings.includes(f))!;
  const repeat =
    "Repeat " +
    describe(area) +
    " with audit scope " +
    r.scope.slice(0, 9) +
    ". " +
    (f.location ? "Inspect " + f.location + ". " : "") +
    "Look for " +
    f.title +
    " (" +
    f.code +
    ").";
  const verify =
    "Repeat the same check and compare the underlying evidence. A skipped check or missing fingerprint cannot verify a repair.";
  const occurrence = r.comparison?.recurring.some(
    (i) => i.fingerprint === f.fingerprint,
  );
  async function copy(value: string) {
    try {
      await navigator.clipboard.writeText(value);
      notify("Copied to clipboard");
    } catch {
      notify("Clipboard blocked. Select text or export this finding.");
    }
  }
  return (
    <>
      <p>
        {f.level === "confirmed"
          ? "Confirmed observation"
          : "Heuristic warning"}{" "}
        · {describe(area)} · {f.code} · {f.fingerprint.slice(0, 9)}
        {occurrence ? " · Also observed in the compared audit" : ""}
      </p>
      <p>
        {f.detail} {f.location}
      </p>
      {area.reference && (
        <a target="_blank" rel="noreferrer" href={area.reference}>
          Inspect original evidence <ExternalLink size={14} />
        </a>
      )}
      <h4>REPRODUCE</h4>
      <p>{repeat}</p>
      <h4>REVIEW & VERIFY</h4>
      <p className="ac-advice">
        {f.advice ||
          "Investigate the underlying cause before proposing a change."}{" "}
        {verify}
      </p>
      {r.links
        .filter((l) => [l.from, l.to].includes(f.fingerprint))
        .map((l, i) => (
          <p key={i}>Possible relationship · {l.reason}</p>
        ))}
      <div className="row">
        <button onClick={() => copy(repeat)}>Copy reproduction steps</button>
        <button
          onClick={() =>
            copy(
              [
                repeat,
                f.detail,
                f.advice,
                "Investigate before proposing a minimal change. Do not apply it.",
                verify,
              ].join("\n"),
            )
          }
        >
          Copy repair prompt
        </button>
        <button
          onClick={() =>
            download("finding-" + f.fingerprint.slice(0, 9), {
              audit: r.id,
              finding: f,
              reference: area.reference,
              repeat,
              verify,
            })
          }
        >
          Export finding
        </button>
        {f.atlas_id && (
          <button onClick={() => investigate(f.atlas_id!)}>
            Investigate with WATSON
          </button>
        )}
      </div>
      <small role="status">{message}</small>
    </>
  );
}

export default function Evidence({
  investigate,
  r,
  previous,
  compare,
  busy,
}: {
  r: Report;
  investigate: (key: string) => void;
  previous: { id: string; started: string }[];
  compare: (id: string) => void;
  busy: boolean;
}) {
  const [level, setLevel] = useState("all"),
    [state, filter] = useState("all"),
    [query, search] = useState("");
  const findings = r.areas
    .flatMap((a) => a.findings)
    .sort((a, b) => a.level.localeCompare(b.level));
  const visible = findings.filter(
    (f) =>
      (level === "all" || level === f.level) &&
      [title(f), f.code, f.location, f.detail]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const lookup = new Map(findings.map((f) => [f.fingerprint, f]));
  const delta = r.comparison;
  useEffect(() => {
    const key = location.hash.split("/")[3];
    if (!busy && key && lookup.has(key)) jump(key);
  }, [busy, r.id]);
  function jump(key: string) {
    setLevel("all");
    search("");
    requestAnimationFrame(() => {
      const item = document.getElementById(
        "f-" + key,
      ) as HTMLDetailsElement | null;
      if (item) {
        item.open = true;
        item.scrollIntoView({ block: "center" });
        item.querySelector("summary")?.focus();
      }
    });
  }
  return (
    <div>
      <div className="px-head">
        <div>
          <h4>
            {r.mode} / {r.scope.slice(0, 7)} · {r.status}
          </h4>
          <h2>Audit evidence</h2>
          <p>
            {new Date(r.started).toLocaleString()} · {r.duration} ms elapsed ·{" "}
            {r.seconds} s budget {r.project && " · project #" + r.project}{" "}
            {r.target && " · target " + r.target}
          </p>
        </div>
        <button disabled={busy} onClick={() => download("audit-" + r.id, r)}>
          <Download size={15} />
          JSON
        </button>
        <button
          disabled={busy}
          onClick={() => download("audit-" + r.id, markdown(r))}
        >
          <Download size={15} />
          Markdown
        </button>
      </div>
      <div className="ac-grid ac-stats">
        {states.map((s) => (
          <button
            key={s}
            aria-pressed={state === s}
            data-status={s}
            onClick={() => filter(state === s ? "all" : s)}
          >
            <strong>{r.areas.filter((a) => a.status === s).length}</strong>
            {s}
          </button>
        ))}
      </div>
      <article className="px-card">
        <div className="px-head">
          <h2>Evidence explorer</h2>
          <button onClick={() => filter("all")}>All areas</button>
        </div>
        <p>
          Tested means the check ran. Open a row for its outcome. Shared step
          durations can overlap.
        </p>
        {r.areas
          .filter((a) => state === "all" || state === a.status)
          .map((a, i) => (
            <details key={describe(a) + i}>
              <summary>
                <span data-status={a.status}>{a.status}</span>
                <strong>{describe(a)}</strong>
                <small>
                  {a.findings.length} findings · {a.duration} ms
                </small>
              </summary>
              {a.note && <p>{a.note}</p>}
              <ul>
                {a.evidence.map((e, k) => (
                  <li key={k}>{e}</li>
                ))}
              </ul>
              {a.drafts?.map((d, n) => (
                <p key={n}>
                  Draft {n + 1} · {d.profile} · {d.kind} ·{" "}
                  {d.actions.join(" → ")} {d.review && " · needs expectation"}
                </p>
              ))}
              {a.findings.map((f, n) => (
                <button key={n} onClick={() => jump(f.fingerprint)}>
                  {f.title} ↘
                </button>
              ))}
              {a.reference && (
                <a target="_blank" rel="noreferrer" href={a.reference}>
                  <ExternalLink size={14} />
                  Original local evidence · subject to retention
                </a>
              )}
            </details>
          ))}
      </article>
      <article className="px-card">
        <div className="px-head">
          <h2>
            Findings · {visible.length} / {findings.length}
          </h2>
          <select
            aria-label="Finding type"
            value={level}
            onChange={(e) => setLevel(e.target.value)}
          >
            <option value="all">All findings</option>
            <option value="confirmed">Confirmed</option>
            <option value="warning">Warnings</option>
          </select>
          <input
            aria-label="Search findings"
            type="search"
            placeholder="Search evidence"
            value={query}
            onChange={(e) => search(e.target.value)}
          />
        </div>
        {!visible.length && (
          <p>
            No matching findings. Check coverage and incomplete evidence above.
          </p>
        )}
        {visible.map((f, i) => (
          <FindingRow
            key={f.fingerprint + i}
            f={f}
            r={r}
            busy={busy}
            investigate={investigate}
          />
        ))}
      </article>
      <div className="ac-columns">
        <article className="px-card">
          <h2>
            <Link2 size={18} />
            Possible relationships
          </h2>
          <p>
            These links suggest what to investigate. Causation is unverified.
          </p>
          {!r.links.length && <p>No matching signal pairs.</p>}
          {r.links.map((l, i) => (
            <details key={i}>
              <summary>{l.reason}</summary>
              {[l.from, l.to].map((id) => (
                <button key={id} onClick={() => jump(id)}>
                  {title(lookup.get(id)!)} ↗
                </button>
              ))}
            </details>
          ))}
        </article>
        <article className="px-card">
          <h2>
            <GitCompareArrows size={18} />
            Audit comparison
          </h2>
          {!previous.length ? (
            <p>Run the same scope again to compare fingerprints.</p>
          ) : (
            <>
              <label>
                Earlier audit
                <select
                  value={delta?.before ?? ""}
                  disabled={busy}
                  onChange={(e) => compare(e.target.value)}
                >
                  {previous.map((p) => (
                    <option value={p.id} key={p.id}>
                      {new Date(p.started).toLocaleString()} ·{" "}
                      {p.id.slice(0, 6)}
                    </option>
                  ))}
                </select>
              </label>
              <p>
                Absent means the finding was missing on a tested follow-up.
                Verify any fix separately.
              </p>
              {delta &&
                groups.map((k) => (
                  <details key={k}>
                    <summary>
                      {k} · {delta[k].length}
                    </summary>
                    {delta[k].map((f) => (
                      <p key={f.fingerprint}>{title(f)}</p>
                    ))}
                  </details>
                ))}
            </>
          )}
        </article>
      </div>
    </div>
  );
}
