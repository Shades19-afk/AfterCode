# Local architecture
Python 3.12 serves both the Next.js static export and API on loopback. This avoids a second runtime for end users. React state consumes newline-delimited JSON using fetch. SQLite replaces a separate database server for the first single-user release.
- aftercode/engine.py defines the Agent protocol, Project and Event models, Atlas discovery and Sherlock source review. Both are deterministic. Each scan iterates them sequentially.
- aftercode/api.py exposes GET /api/health and GET /api/projects. POST /api/projects accepts a JSON object with a path string and returns an id. POST /api/projects/{id}/scan streams events. POST requests require X-Aftercode set to local.
- Event fields are agent, status (pass, warn, error, skip), check, location, detail, action and UTC at. Mirror changes in web/app/page.tsx. The CLI --json emits the same event records, one per line.
- SQLite projects stores id, unique absolute path, framework, manager and latest report JSON. Each finished stream replaces the previous report. Concurrent scans are last writer wins. AFTERCODE_DB overrides the database path.
- Scanner reads at most 500 eligible source files, up to 256000 bytes each, reporting the first marker per file. It excludes hidden directories and typical generated trees. File walks may skip inaccessible paths. This is heuristic coverage. CLI exit status describes command completion only.

## Local persistence

SQLite schema changes run in order under a write lock with a second version check. Version 1 backfills runs from each nonempty last report. GET /api/projects/{id}/runs lists runs and GET /api/projects/{id}/compare takes before and after run IDs. Warnings match by agent, check and location. Incomplete follow-ups leave absent warnings unverified.

Version 2 adds investigations independently of project registrations. Each row stores a UTC creation time, outcome, summary and the serialized ORBIT report, including its redacted searchable lines. No original upload, archive paths or raw request body are written by the importer. History remains on disk until the local database is cleared.

## ORBIT

- POST /api/investigations streams the raw text or ZIP body using the same local request guard as scans. Analysis runs off the event loop. A completed report returns with its ID. GET /api/investigations lists up to 30 newest summaries and accepts a before ID for pagination. GET /api/investigations/{id} reloads a saved report. CLI diagnosis shares the analyzer and does not write history.
- aftercode/ingest.py bounds both input and expanded text to 2 MiB, with at most 100 archive entries, 20,000 lines and 4,096 characters per line. It reads stored or deflated UTF-8 log files in memory. Part numbers identify eligible members in archive order. One-based line numbers reset per part and include blank lines. Zoned timestamps normalize to UTC. Time-only values keep their clock time. ANSI controls are stripped. Redaction covers common credentials, assignments, URLs, masking directives, key blocks and recognizable source excerpts. Review custom formats before import.
- aftercode/rules.py defines ordered parsers. A rule supplies its ID, stage, signature, explanation, cause hypothesis, guidance and verification. The first matching signature per sanitized line supplies the evidence. Add a labeled fixture when adding a parser.
- aftercode/orbit.py builds typed findings and observed stages. It groups repeated messages by signature, stage, source location and normalized text. It retains occurrence counts and up to five example lines per group, plus the searchable log. An adjacent location line may supply context. Specific signals outrank wrappers and generic terminations. The earliest specific diagnostic wins with test summaries ranked lower. Wrapper links use proximity in the same part and indicate possible cascades. Warnings remain separate. Confidence describes signature and location support, not a measured probability. Unknown errors and exit-only logs may establish failure without establishing cause.
- A success outcome requires explicit completion evidence in each nonempty part and no recognized errors. Stage order follows first observation. Parallel jobs may interleave. Analysis stops above 200 distinct diagnostics or at cooperative time checks after 12 seconds. No commands, remote services, source writes or AI calls are involved.
- web/app/pipelines.tsx owns import and history. pipeline-report.tsx renders reports, filters evidence and produces local downloads. Markdown includes findings and evidence excerpts. JSON also contains the sanitized log.

## SCOUT execution

The CLI and API share aftercode/scout. models.py validates the target, settings and scenario at the execution boundary. No step accepts JavaScript, shell commands, file paths or arbitrary selectors. checks.py plans a document load and either eight baseline checks or the user's actions. The only page evaluation is the fixed baseline probe. Locators use Playwright roles, labels, text and test IDs. Assertions observe a rendered state. Success on an action alone makes no claim about persistence.

The API queues up to eight jobs behind a thread pool. AFTERCODE_SESSIONS selects one or two concurrent jobs per server process. Each worker owns an asyncio loop capable of launching subprocesses on Windows. CLI processes run independently. A job launches a Playwright browser and uses a new isolated context for each viewport in sequence. Desktop is 1366×768, tablet 820×1180 and mobile 390×844. These are viewport checks. The browser adapter uses Chromium by default. Firefox and WebKit are selectable in the API configuration for development with matching binaries.

The router checks requests and redirect destinations against the selected origin, disables service workers, blocks WebSockets and limits each viewport to 250 routed requests. Baselines permit GET, HEAD and OPTIONS only. The page can still have side effects. Use disposable apps. Each context records at most the remaining run event budget of 100. Console warnings remain events. The baseline samples after document load plus a short settling interval. Explicit browser exceptions, failed requests and undecodable images can fail the baseline. Layout and accessibility signals are heuristic warnings. Policy gaps or unfinished checks can be inconclusive. Custom scenarios report their asserted workflow independently of unrelated console errors.

The default action timeout is five seconds and the default execution budget is 90 seconds, configurable up to 30 seconds and 300 seconds respectively. Pauses take effect between steps and consume wall time. Stop cancels active work, allowing browser startup and teardown to finish safely. Unfinished actions never count as passed. A failed scenario skips its remaining steps in the current viewport. Baselines continue gathering independent signals. Cleanup closes contexts and browser handles. Hard termination can lose in-flight state or leave incomplete artifacts.

### Local data flow

- GET and POST /api/scout/library list and save definitions. Supply a key query parameter to edit. Each definition can reference a registered project.
- POST /api/scout/runs validates a configuration and returns an execution ID. GET on the collection returns active IDs and completed history. GET /api/scout/runs/{id} returns the report. Append /stream to follow NDJSON snapshots. POST to /pause, /resume, /stop or /remove for lifecycle controls and evidence deletion.
- The dashboard renders the latest actual JPEG via /files/preview and can download named evidence via /files/{name}. Ordinary frames are throttled at step boundaries. Failures, explicit captures and final steps request persisted screenshots, limited to 12 per run by default. A preview is a sampled frame, not continuous screen sharing. Optional trace ZIPs contain filtered Playwright action events. The raw temporary archive is removed after filtering. Optional WebM is unmasked.
- store.py adds scout_library and scout_runs through idempotent table creation on first SCOUT use, leaving the existing project and ORBIT schema version unchanged. Completed JSON reports include configuration, steps, timestamps, classifications, console/network evidence and artifact references. Files live under a run-specific directory. Retention clears media references while preserving reports. Live comparison uses matching scenario names, step IDs, actions, expectations and locators. CLI and dashboard histories share the configured database.

## TESLA planning and review

TESLA uses SCOUT's executor, validated actions, origin guard, isolated contexts, stop and pause events, file retention and persistent reports. Each campaign runs sequentially on the existing worker pool. AFTERCODE_SESSIONS sets the server-wide limit to one or two. Individual campaigns never create their own pool.

### Discovery and graph

POST /api/tesla/discover accepts Settings and returns an ID. GET /api/tesla/{id} provides the current graph, proposals, progress, SCOUT snapshot, evidence references and coverage. GET /frame under the same ID serves the latest actual SCOUT frame. POST /pause, /resume or /stop controls work. The UI polls during active runs. Closing the view does not stop a campaign.

discovery.py observes a fresh read-only baseline using a fixed DOM probe. The graph contains page URLs, stable IDs within the plan, control names, types, constraints, grouping, links and visible notification/loading signals. It does not capture input contents. The mobile profile adds a second survey and merges newly visible controls. A breadth-first queue deduplicates URLs, checks the selected origin, and excludes risky, ambiguous or unsupported links. Discovery has no click or submit loop. The default page limit is three, maximum eight. Each page supplies at most 100 controls. A plan holds at most 120 proposals.

### Deterministic planning

The Planner interface in planner.py consumes interface descriptors and profiles and returns typed cases. It has no browser, storage or execution authority. The semantic planner uses observed links, native constraints, ARIA relationships and labels. Profiles vary the interaction sequence and make no predictions about a person's behavior.

| Profile | Examples |
| --- | --- |
| Normal | Same-origin navigation, form proposals, file selection, tabs, filter control state |
| Impatient | Double activation, early reload and duplicate submission checks on disposable data |
| Mobile | Touch activation, mobile controls, portrait to landscape |
| Poor network | Added request latency, interrupted requests and a reviewed retry outcome |
| Keyboard | Tab focus heuristic, Space, Enter and Escape on supported controls |
| Non-technical | Empty required values, invalid formats, validation feedback and unclear navigation |

The compiler adds a developer contract only when explicitly supplied. Free-text assertions use exact visible text. The optional persistence sequence starts with an absence check and requires success before refresh, a saved marker, a revisit and a second saved marker. An earlier failure skips dependent checks. Closing the context clears local fixture state. The engine does not assume server records can be safely removed.

### Execution, reproduction and interpretation

POST /api/tesla/{id}/execute accepts approved IDs and expectation options, never raw browser code. The server recompiles the stored proposals and checks consent. A phase has a configurable wall-time budget of 5–300 seconds. Discovery reserves one interaction per viewport load. Execution reserves the initial load plus the full step count for each attempt, including assertions. The default is 60 operations per phase, maximum 200. An unaffordable run is skipped before starting. Pauses consume elapsed time. Cleanup may extend past the nominal budget.

The initial result remains separate from opt-in reproduction. The default is three extra attempts, maximum five. Fresh contexts reset browser-local state. Reproduction requires an explicit resettable-fixture declaration, blocks write requests and excludes rapid duplicate actions and other ineligible cases. Classifications compare the original failing step and outcome with independent attempts. Different failure steps, blocked resources or missing prerequisites limit confidence. A timeout or a missing navigation alone cannot establish that a button is unimplemented.

Confirmed results count affected workflows. Multiple profiles can expose the same defect. Heuristic observations such as unchanged visible state, absent focus styling and lingering progress indicators are suspicious. Native constraints and developer contracts can support confirmed failures. Linked console and network signals provide context without proving causality. Coverage compares attempted controls with the subset targeted by generated plans. A successful interaction does not verify the business requirement.

POST /api/tesla/{id}/export returns a resolved SCOUT scenario, Markdown plan and TypeScript source. Fixed action templates quote data values. Exported tests require explicit disposable-target confirmation. The dashboard can save scenarios through SCOUT's library endpoint. The last eight campaigns are held in process memory with idle eviction. Restarting the server clears the graph and review decisions. Saved scenarios, evidence and individual SCOUT reports remain in SQLite and the artifact directory.

## Nexus · approved contracts
The dashboard sends POST /api/nexus/runs with a reviewed SCOUT definition, approved flag and a single typed rule. The server validates the payload before using SCOUT’s bounded worker pool and active registry. NexusJob captures the selected before snapshot at a SCOUT step boundary and evaluates the outcome at the last successful boundary. A split double action is expanded before SCOUT validates the scenario length. Polling, cancellation, storage, retention and reports use SCOUT’s existing endpoints. TESLA hands off through the Test Library. No frozen module or schema change is required.

Only the fixed DOM probe and explicitly scoped response projection supply observations. nexus_core compares snapshots without browser or database access. Missing or invalid evidence yields an inconclusive run. Only approved rules are executed in the dashboard. The pure comparison API reserves inferred results for review. See NEXUS.md for constraints.
