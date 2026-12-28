# ATLAS · Mission Control

The registry also exposes [FORGE](FORGE.md) as an explicit hybrid proposal agent. It shares the ATLAS inference slot but has no automatic audit task. Open **Repair Proposals** to review the source and authorize local generation and preparation. The scheduler cannot authorize execution, application or release.

ATLAS schedules the eight existing Audit Centre engines. The original **Atlas** setup inspector is still deterministic and has the task ID `project`. AI planning is optional. The CLI and ordinary audits work without a model, HTTP transport or cloud credentials.

## Run locally

From the project root with Python 3.12 and a built dashboard, use PowerShell.

```powershell
.\.venv\Scripts\python.exe -m aftercode serve
```

Open http://127.0.0.1:8765 and select **Audit Centre → Mission Control → Use built-in sample**. Choose **Start audit**. For a new checkout, follow the [README](README.md) for dependencies and the production build. Browser checks need Chrome or Playwright Chromium.

| Execution mode | What happens |
| --- | --- |
| Deterministic audit | Selected checks run in stable order by default. No provider access. |
| Custom workflow | Expand each group, set priority, prerequisites and a time ceiling, and optionally require human review before dispatch. |
| Prepare local investigation | Run deterministic checks and index up to 12 records ordered by reliability for local review. No inference. |
| AI-assisted planning | Request one structured proposal for already eligible checks. Review the ordered subset, input labels, dependencies and reduced time limits. Approve it or reject it to use the deterministic schedule. |

To try a gate, select **Custom workflow** with the built-in sample. Set **project** to require review and set **sherlock** to run after **project**. Start the audit. **Pause dispatch** lets existing work finish. Approve the queued task and resume. Rejecting a task skips dependent work. Cancel individual tasks in the selected node or stop the whole audit. The wall clock keeps running during review, even when paused. A queued audit gets its worker before the clock starts.

The graph shows execution groups. Select a node with a pointer or keyboard to inspect its objective, prerequisites, attempts, input records, engine output and local artifact links. The timeline is newest first. Open a historical run and move **Replay task states** to inspect recorded transitions. Replay never launches checks. Totals refer to the final checkpoint. Reports from before 6A have ordinary audit evidence only. JSON includes mission details. Markdown remains the human-readable audit summary.

A completed task can still have confirmed defects. Inspect each engine's status and findings. Missing inputs, incomplete probes and unavailable artifacts are never proof of success. Only the requested deterministic coverage determines the audit result. An unavailable planner has a separate failure or fallback event. Reopen Mission Control after a refresh to see active work. An interrupted worker leaves its last checkpoint for review. Re-run explicitly with fresh approval.

## Source-aware investigations

An optional [WATSON](WATSON.md) task runs after the selected groups settle. Choose a registered project with an existing [local code index](CODE_INTELLIGENCE.md) to retrieve source matches. Planning consent cannot authorize investigation, source sharing, embeddings or external transmission. The planning provider still sees only the bounded planning metadata described below.

## Optional inference

Install only the optional HTTP transport in your environment, then restart AfterCode.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
```

- For local Ollama, run your existing service at `127.0.0.1:11434`. In assisted mode use **Check connection** and choose an installed local model. ATLAS never pulls weights. A missing server, missing package, unsuitable model or rejected plan leaves deterministic checks available.
- For a compatible service set `AFTERCODE_AI_BASE_URL` in the server environment, including the API prefix such as `/v1`. Use HTTPS or a loopback HTTP server. Supply `AFTERCODE_AI_KEY` through your environment's secret manager if required. Restart the server. Explicitly approve the configured endpoint before discovery or inference. The endpoint must support model listing for discovery, chat completions and JSON output. Disable streaming if SSE or usage streaming is unsupported. Providers may charge for requests. No endpoint or key is accepted in the audit payload.
- Approve metadata sharing on each assisted submission. Only bounded capability IDs, task dependencies, permission labels, time limits and evidence labels are passed to the model. No raw repository, URLs, filenames, logs, screenshots, page text, workflow values, model narrative or user secrets enter the prompt. A compatible service can retain submitted metadata under its own policy. Use only trusted services and installed local models.
- Start with 90–120 seconds for assisted runs to leave time for review. One inference runs at once per server process. Default limits are 4096 context tokens, 512 output tokens, 45 seconds and zero retries. Input admission estimates UTF-8 bytes plus overhead. Actual token accounting depends on provider usage fields. An optional five-minute, 16-entry process cache revalidates matching local proposals.
- For a 6 GiB GPU and 24 GiB host, start with the 4096 MiB installed weight limit. Disk size is a screening measure. Runtime memory also depends on context, precision, offload and other GPU clients. Lower the limits or use deterministic mode if resources are scarce.

## Resource and approval boundaries

The default is one active task with 1536 MiB of admission reservations, up to 16 task starts including planner and host retries. At most four groups can run concurrently. Each audit uses one browser at a time on the shared SCOUT pool, which defaults to one worker and caps `AFTERCODE_SESSIONS` at two. The process CPU counter includes unrelated server work. Reservations are estimates. There is no OS memory enforcement or attribution of GPU usage.

Browser targets stay loopback-only. Use isolated synthetic data. A reviewed scenario and matching rule must pass the original Audit Centre validation. Repeats need their own permission. TESLA discovery remains read-only. Task review adds an approval and cannot supply either browser consent. Browser work never retries automatically. Cancellation waits for safe browser boundaries and may take longer than the time limit. Already-running filesystem reads can finish in a worker thread after cancellation. Their results are discarded.

## Verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_atlas.py
.\.venv\Scripts\python.exe benchmarks/atlas_browser.py
.\.venv\Scripts\python.exe benchmarks/5d/baseline.py verify
```

The browser check uses a temporary database and the built-in sample. For an explicit genuine local smoke test, append an installed Ollama model ID as the sole argument to `benchmarks/atlas_browser.py`. The test opts into metadata sharing and approves only the synthetic sample plan. Ordinary unit tests use mocks. See [AI architecture](AI_ARCHITECTURE.md) for contracts and [AI baseline](AI_BASELINE.md) for the frozen comparison.
