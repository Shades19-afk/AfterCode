# AfterCode

Local-first inspection, browser testing and evidence review for developers building with AI.

**Milestone 12 local preview** · [Start here](GETTING_STARTED.md) · [Install or uninstall](INSTALLATION.md) · [Workspace guide](USER_GUIDE.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Privacy](PRIVACY.md) · [Security](SECURITY.md)

Open **Overview → Start walkthrough** for a seeded assertion failure and corrected control. Choose **Check my app** for an ATLAS audit. Use Ctrl/Cmd + K to find tools. Run `python -m aftercode.product doctor --json` to inspect local prerequisites. No model required.

[What changed](CHANGELOG.md) · [Evaluation](FINAL_EVALUATION.md) · [Website and download centre](WEBSITE.md) · [Recorded demo](launch/media/demo.webm) · [Release gates](RELEASE_CHECKLIST.md)

This branch builds on the newest available public work through 7A and partial 10. Independent repair execution, Docker execution, hosted GitHub sync, ECHO and Prompt vs Product are not included. The npm launcher, VS Code links and limited sample MCP server are private preview utilities.

## Workspaces

Open **Repair Proposals** to review a single application defect with [FORGE](FORGE.md). Select a registered project and a developer objective or supported WATSON citation. Review the plan and explicitly approve local Qwen sharing and isolated preparation. Inspect the diff, compare alternatives, export, reject or delete the copy. Original files stay untouched. [Generation measurements](REPAIR_GENERATION_EVALUATION.md) cover structural acceptance only.

Open **Audit Centre → Mission Control → AI Evaluation** to compare recorded methods and inspect validation decisions without calling a provider. WATSON also offers opt-in local investigation strategies with individual claim review. See [6D evaluation](AI_EVALUATION.md), [validation analysis](VALIDATION_ANALYSIS.md) and [repair readiness](REPAIR_READINESS.md).

[Code Intelligence](CODE_INTELLIGENCE.md) adds opt-in local indexing, syntax-aware search, a dependency graph, Git activity and source-linked WATSON investigations. Install `requirements-code.txt`, register a project, then choose **Code Intelligence → Index project**. Source sharing needs its own approval. See [retrieval evaluation](RETRIEVAL_EVALUATION.md) for the measured results.

[WATSON](WATSON.md) turns saved Audit Centre findings into ranked hypotheses with supporting evidence, alternative explanations and verification steps. Open a finished audit and choose **Investigate**, or enable **WATSON after audit** in Mission Control. Quick mode is local. Standard and Deep can use an explicitly approved model. Read the [32-case evaluation](INVESTIGATION_EVALUATION.md) before interpreting confidence.

Inspect project setup and source markers, investigate exported pipeline logs and verify browser workflows against authorized running apps. AfterCode runs locally without an AI key.

[ATLAS Mission Control](ATLAS.md) adds live task dependencies, custom workflows, approval queues, local evidence preparation and recorded replay to **Audit Centre**. Deterministic mode is the default. For optional planning, install `requirements-ai.txt`, check an existing Ollama installation or explicitly approve a configured compatible endpoint, then review the proposed schedule. See [AI architecture](AI_ARCHITECTURE.md) for the metadata boundary and extension contracts.

[Audit Centre](INTEGRATED_EVALUATION.md) coordinates all eight local modules. Open **Audit Centre → Use built-in sample → Start audit** for a read-only first result. To inspect your own setup, select a registered project or enter its local directory. Supply a loopback app URL and optional UTF-8 CI log. Quick, Standard and Deep are editable through Custom Check. Missing inputs are skipped. Approve multiple loads separately. For business checks, save a scenario in Test Library and a matching expectation in Nexus, then review both in the centre.

Use the coverage rows to distinguish tested, skipped, unsupported and inconclusive areas. Open native evidence before acting on correlations. Compare matching audit scopes and export JSON or Markdown. See [product limits](PRODUCT_LIMITATIONS.md), [AFTERFRAME scope](REAL_WORLD_VALIDATION.md) and the [reproducible research baseline](AI_BASELINE.md).

[Use BOLT Performance](BOLT.md) for loopback browser measurements, project budgets, reviewed interaction diagnostics and historical comparisons. Open **Performance** in the local dashboard with Chrome or Playwright Chromium installed.

[Use PIXEL Visual Testing](PIXEL.md) to compare approved screenshots and inspect responsive, interaction and accessibility findings on authorised disposable pages.

[Try Nexus on a local ticket demo](NEXUS.md) to verify business outcomes on saved workflows.

## Windows quick start
1. Extract the entire ZIP. Install Python 3.12 with the Python launcher. Internet access is needed on first launch for Python packages.
2. Double-click Start-AfterCode.cmd from the extracted folder. Leave the console open.
3. Open http://127.0.0.1:8765 and select **Projects → Inspect sample**. Expect six entries including four warnings. Expand a row to see the evidence. Try an absolute path to a local source folder such as C:\dev\DocuMind. Select the app folder containing package.json.
4. Press Ctrl+C in the terminal to stop. To use the CLI from PowerShell, run the following in this folder after setup.

    .\.venv\Scripts\python.exe -m aftercode scan examples/tiny --json

## Manual setup
Run from this folder with Python 3.12. Activate the virtual environment with .venv\Scripts\activate.bat in Windows Command Prompt or source .venv/bin/activate on Linux/macOS.

    python -m venv .venv
    # activate as described above
    python -m pip install -r requirements.txt
    python -m aftercode scan examples/tiny
    python -m aftercode serve

The archive includes the static dashboard. For source checkouts or frontend edits, use Node 24 and run npm --prefix web ci then npm --prefix web run build before starting the server. Restart the server after rebuilding. If you change Python requirements, rerun pip install manually.

## SCOUT browser testing

Use Python 3.12 and run the following in PowerShell at the project root. Skip virtual environment creation if it already exists. The included launcher also installs Python dependencies. Install Chromium separately. SCOUT can use installed Chrome when the bundled Chromium executable is absent.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m playwright install chromium
    .\.venv\Scripts\python.exe -m aftercode serve

For a source checkout without the static dashboard, run `npm.cmd --prefix web ci` and `npm.cmd --prefix web run build` before starting the server. Open http://127.0.0.1:8765 and choose **Live Testing**. In a second terminal start the synthetic application.

    .\.venv\Scripts\python.exe examples/scout/server.py

1. Inspect **http://127.0.0.1:4177/broken/** with the default desktop and mobile baseline. Check the exception, failed image and inventory requests, and mobile overflow warning. Baseline uses fresh contexts and blocks non-read requests. It cannot establish whether buttons work or data persists.
2. In **Test Library**, import `examples/scout/profile.json`, review the steps, optionally assign a registered project and save. Choose **Review & run**. Start the test and confirm the disposable target. The form claims success but the assertion after reload fails. Expand that step for the screenshot.
3. Change the target to **http://127.0.0.1:4177/fixed/** and start again. Compare with the earlier run. The corrected fixture stores a synthetic name in localStorage. **Rerun** repeats the saved run settings, including its original URL.
4. Try `note.json` for the inactive button, `inventory.json` for stock loading and `control.json` for a working keyboard and synthetic upload workflow. The broken fixture deliberately throws an exception, returns HTTP 503 for inventory and HTTP 404 for its badge, and sets a 520 px minimum width. Both versions are local and disposable.

### CLI examples

    .\.venv\Scripts\python.exe -m aftercode test --url http://127.0.0.1:4177/broken/
    .\.venv\Scripts\python.exe -m aftercode test --scenario examples/scout/profile.json --json
    .\.venv\Scripts\python.exe -m aftercode test --scenario examples/scout/profile.json --url http://127.0.0.1:4177/fixed/ --headed --trace
    .\.venv\Scripts\python.exe -m aftercode test --scenario examples/scout/control.json --viewport tablet --video --timeout-ms 5000 --budget-s 90

Exit 0 means passed, possibly with warnings. Exit 1 means a confirmed failure. Exit 2 covers invalid input, missing infrastructure, inconclusive results and stopped executions. SCOUT saves CLI results to the same local history as dashboard runs.

### Scenario format and safety

Use a UTF-8 JSON object with `name`, `url` and 1–50 `steps`. SCOUT opens the URL first. Each step has an `action`, optional `timeout_ms`, a `target` for element actions and a `value` when needed. Choose `by` from role, label, text or testid. Role defaults to button. The editor lists the available actions and fields. Navigation and URL assertions take same-origin paths. Text assertions default to exact visible text. State assertions support checked, unchecked, enabled, disabled, hidden, empty and `value:expected`. Upload always attaches a built-in text sample.

Only run reviewed scenarios on authorized, disposable apps. A scenario can change application data. Never use real credentials or payment controls. No recorded login session is reused. Loopback targets are allowed by default. To opt into a staging origin, set `$env:AFTERCODE_STAGING_ORIGINS="https://staging.example.test"` before starting the server or CLI. Use comma-separated exact origins. Only the selected origin is allowed per run. External assets, WebSockets, service workers and frame navigation may be blocked. Browser routing is a testing guardrail, not an operating-system network sandbox.

Scenario values, screenshots and optional video can expose visible data. Use synthetic data only. Reports omit headers, request bodies and cookies. Screenshots mask password, card autocomplete and data-private elements. Video has no masking. Traces retain action timing without DOM snapshots or network content. Delete artifacts from the execution panel. This keeps the step history. The default evidence folder is `~/.aftercode/scout-artifacts`. Set AFTERCODE_ARTIFACTS, AFTERCODE_KEEP_RUNS (20) and AFTERCODE_ARTIFACT_MB (500) to configure storage. Limits are applied when a run finishes.

## TESLA Auto Test

Start AfterCode and the SCOUT fixture as above. Open **Auto Test**, enter `http://127.0.0.1:4177/broken/`, select profiles and choose **Discover workflows**. The discovery budget and selected profiles apply to that plan. Rediscover after changing them. Discovery reads visible controls and follows bounded links on the same origin. Even a GET can have application-specific side effects. Use a disposable environment.

1. Select a page or control in the graph to filter proposals. Expand a workflow to review targets, generated data, preconditions, permissions, assertions and cleanup. Heuristics may identify a suspicious interaction without proving a defect.
2. For **Add note**, approve the observation alone to check for visible change. To test the business requirement, enter `1 note` as the expected visible text before approving. TESLA cannot infer that count from the button.
3. For **Submit**, enter `Profile saved` and check persistence. TESLA checks that the synthetic name was initially absent, verifies the success text, refreshes and looks for the name again. If present, it also navigates back to the original path and checks again. The first failed prerequisite stops later steps.
4. Approve only reviewed workflows. Enable repeats only when closing the browser context resets all relevant state. Reproduction blocks write requests on the initial run too. Do not use this mode for workflows requiring backend writes. Choose **Run approved** and confirm the target. Pause takes effect between steps. Results include evidence from actual SCOUT runs and observed transitions.
5. Compare with `http://127.0.0.1:4177/fixed/`. Save tests to the Test Library or download SCOUT JSON, a Markdown plan or a Playwright TypeScript spec. Use Live Testing history to inspect earlier runs. Plans live in server memory and can expire. Saved tests and SCOUT evidence use local storage.

To try the second disposable fixture, run `.\.venv\Scripts\python.exe -m examples.tesla.server` and inspect `http://127.0.0.1:4178/broken/` and `http://127.0.0.1:4178/fixed/`. It exercises form boundaries, search, a dialog, an ARIA tab, a filter, retry, repeated operations, loading and navigation. The six profiles are bounded interaction patterns. They do not model all user behavior or measure source coverage.

### Execute a TypeScript export

From the repository root, install web development dependencies once, then put a reviewed export named `workflow.spec.ts` in `web`. Use a disposable target. The base URL setting overrides the origin and preserves the exported page path. The test runner needs its own Chromium installation.

    npm.cmd --prefix web ci
    Set-Location web
    npx.cmd playwright install chromium
    $env:AFTERCODE_DISPOSABLE = "1"
    $env:AFTERCODE_BASE_URL = "http://127.0.0.1:4177"
    npx.cmd playwright test workflow.spec.ts --workers=1
    Remove-Item Env:AFTERCODE_DISPOSABLE
    Remove-Item Env:AFTERCODE_BASE_URL
    Set-Location ..

To repeat the synthetic evaluation after installing the development requirements, run `.\.venv\Scripts\python.exe -m examples.tesla.benchmark` and `.\.venv\Scripts\python.exe -m examples.tesla.verify_exports` from the root. The first command writes `tesla-results.json`. The second uses installed Chrome, npm and temporary specs. See PROGRESS.md for results and limitations.

## Evaluate an authorized local app

Open **Auto Test** and enter the loopback URL of an application you control. Check the profiles and resource limits, discover workflows, and review the proposed interactions and business expectations. In **Results & evaluation**, open a finding and select a human decision. Export JSON or Markdown before the campaign expires. Decisions are stored in that browser and remain separate from the original classification. Review local URLs and evidence before sharing.

The [independent evaluation](EVALUATION.md) covers 30 paired defects in three new local applications. See [benchmark instructions](benchmarks/README.md) for replay commands and [limitations](LIMITATIONS.md) for known blind spots. The synthetic results do not establish accuracy on a particular external project.

## Investigate pipeline failures

Open **Pipelines** and paste output or drop a UTF-8 .log, .txt or exported GitHub Actions ZIP file. Remove sensitive content first. Keep both the upload and expanded logs within 2 MiB. Choose **Analyze log** to inspect the probable cause, expand evidence and review a suggested solution. Use the history sidebar to revisit investigations.

From an activated Python environment, run any of the following commands.

    python -m aftercode diagnose build.log
    python -m aftercode diagnose build.log --json
    Get-Content -Raw build.log | python -m aftercode diagnose -

The last example uses PowerShell. CLI diagnosis does not save history. A zero CLI exit code means analysis completed. Read the report status for the pipeline outcome. A line reference such as 2 · L18 means line 18 in the second log inside an archive.

## Interpretation and privacy
Pass means the named static check completed. A script declaration says nothing about runtime success. Warnings need human review. A skip can indicate incomplete coverage. Static scans need no model or API key. Use trusted local folders only. Keep this single-user service on loopback. Project paths, scan history, proposal metadata and imported investigation reports including redacted log lines remain in ~/.aftercode/projects.db by default. Delete retained [FORGE workspaces](FORGE.md) before clearing the database. Copies, exported patches and browser artifacts have separate lifetimes. Automatic redaction can miss custom secrets. Review logs before import and reports before sharing.

See PROGRESS.md for the next task and CONTRIBUTING.md for tests.
