# AfterCode Milestone 12 evaluation

**Decision · hold public release.** This is an implemented local preview of the available product. All results below are automated observations on controlled synthetic inputs. There was no human usability study or testing on public applications.

## Scope and provenance

The starting workspace contained no project files or bundles. The repository's main branch was at bbaf704. The newer milestone-5a-nexus branch at 31ddcac contained FORGE 7A plus partial model work from 10. The preview branches from that commit. No later bundles, local 7B–9 work or authorized local copies of AFTERFRAME and DocuMind were available. The inherited 10 handoff cites 266 application and 30 benchmark checks. This base actually supplied 183 and 20. Historical results remain separate.

The implemented experience covers 18 dashboard routes, real project and audit history, the sample tour, Check my app, compact and expanded execution, approval boundaries, audit issue details, private packages and a separate static website. The overview summarizes the last 48 retained audits, distinguishes missing evidence and filters comparable scopes. There is no readiness score. Standalone engines retain specialized histories, evidence and action sets. Requirements notes and selected Git paths support manual review only.

## Acceptance matrix

Linux, Python 3.12.14, Node 24.22.3 and Chromium 156.0.8078.79 through Playwright. The host Chromium and FFmpeg binaries were mapped into an isolated Playwright cache. Used disposable databases, loopback targets, a clean developer environment and a separate core-only Python environment.

| Workflow | Outcome | Evidence and limits |
|---|---|---|
| 1 · Installation and startup | Passed on Linux | Fresh dependencies, production static export, extracted ZIP imports and CLI, offline local npm install, health response and dashboard. Port collision and missing optional modules diagnosed. Windows launcher reviewed only. |
| 2 · Onboarding | Passed | First automated Field notes failure in 6.29 s from navigation, 4.59 s from the submit step. The 76.24 s paced silent recording includes review, two separate approvals, reload and resume. |
| 3 · Projects | Passed | Registered the tiny sample, ran again, reloaded the selection and rejected an invalid folder. |
| 4 · Sample inspection | Passed | Six static events and four warnings. Issues visible in 0.71 s from tapping Inspect sample in the acceptance run. This excludes setup time. |
| 5 · Browser and discovery | Passed | SCOUT reproduced the count failure and passed the same assertion on the supplied correction. TESLA discovery, review and cancellation exercised. |
| 6 · CI | Passed | ORBIT identified TS2345. The audit export excluded the synthetic bearer value. A 6,001-line paste previously stalled browser editing. Large pastes now stage a local file before analysis. Two runs took 0.35 and 0.24 s from Analyze log to finding. |
| 7 · Business logic | Passed in engine tests | Approved Nexus count change failed on broken behavior and passed on the control. No arbitrary prompt execution. |
| 8 · Visual | Passed | PIXEL ran in both combined audits. Regression tests covered disposable visual replay. No claim of complete visual coverage. |
| 9 · Performance | Mixed as expected | BOLT recorded HTTP and page script errors on the broken target. Measurement was inconclusive and the audit partial. Corrected target returned median evidence and seven tested areas. The supplied CI failure remained. |
| 10 · AI settings | Partial | Local settings UI, disabled providers, routing and offline doubles exercised. No actual inference, provider billing, model downloads or native credential storage validation. |
| 11 · Investigation and source | Passed locally | WATSON single-finding selection, explanations, feedback, comparisons, TypeScript indexing, search, graph, citations, stale checks and rebuild. Recorded AI Evaluation exercised without inference. |
| 12 · Repair proposals | Partial | Deterministic model double. Real FORGE review gates, isolated preparation, highlighted diff, export, stale rejection, cleanup and unchanged original bytes checked. Model quality remains unmeasured here. |
| 13 · Independent verification | Blocked | JUDGE is a disabled handoff. No generated candidate was executed or applied. The walkthrough checks a predefined fixture variant only. |
| 14 · Reports | Passed for available reports | Filter, deep link, compare four recurring items and JSON download verified. Existing Markdown available. No ECHO engine. |
| 15 · CLI | Passed | Original scan and diagnose plus launcher doctor, structured JSON, port selection and serving. |
| 16 · VS Code | Partial | Private VSIX built and unpacked. Activation and three loopback links checked with a host double. Native VS Code unavailable. |
| 17 · MCP | Passed for two tools | Independent JavaScript SDK client initialized stdio, listed and called environment and inspect_sample. Rejected arbitrary paths and unsupported tools in tests. |
| 18 · Persistence | Passed | Selection, rail, theme, guided results and evidence survived reload. Uninstall retained SQLite. No cross-version restoration exercise. |
| 19 · Execution and recovery | Passed for ATLAS | Pause, resume, dependency graph, replay, approvals, cancellation, retry and clearing repeat consent after a budget edit. Expanded preview reused two 27,386-byte frames on one real run and expired with the job. Standalone stop controls depend on native APIs. |
| 20 · Removal | Partial | Offline npm uninstall removed the executable and kept the database. Native editor and Windows removal require target systems. |

## Quality checks

- Python unittest discovery passed 192 of 192 in 89.395 s, including nine new tests. The first baseline run failed one stale FORGE test double. It now patches the current route adapter and keeps export and integrity assertions. FORGE now accepts ATLAS complete and historical completed statuses while blocking partial evidence. The existing Starlette TestClient deprecation warning remains.
- All 20 available offline benchmark tests passed across 4C (3), 5D (3), WATSON (2), retrieval (3), evaluation (5) and FORGE (4). The sealed replay verified 49 engine and seven design hashes. No frozen source, manifest or output was changed.
- Ruff lint and format, mypy on 90 sources, pip check in both environments, npm dependency checks, frontend formatting, TypeScript and the production build passed. The web npm audit reported zero known vulnerabilities in this run. This is a limited dependency check.
- Chromium journeys covered the new shell, onboarding, audit, evidence, recovery and distribution. Legacy ATLAS, WATSON, retrieval and evaluation journeys ran with navigation adjustments for the drawer and advanced disclosure outside the frozen tree. FORGE used the adapter double. See CONTRIBUTING.md for reproduction.
- Checked dashboard and launch site widths of 320, 360, 390, 768, 1024, 1366, 1440 and 1920 CSS px, including long paths, empty and populated views. No horizontal page overflow in the final scripted states. Checked touch navigation, both command shortcuts, Escape, modal focus containment, browser history, reduced motion and 200% CSS zoom emulation.
- The bundled axe-core WCAG A/AA rule selection reported zero violations in the final sampled route states at 1366 px in both dashboard themes and on the launch site. Fixed shared control names, file labeling, Visual Testing contrast and a light warning badge that measured 4.32 to 1 in populated evidence. Native browser zoom, physical touch devices, screen reader sessions and other browser engines remain unverified. No WCAG certification is implied.

## Performance

Six alternating pairs of fresh Chromium contexts against two loopback production exports, with identical empty databases and a shared browser executable. The baseline was rebuilt from 31ddcac. Run `python scripts/measure.py paired BEFORE_ORIGIN AFTER_ORIGIN` with both servers running.

| Median | Baseline | Preview |
|---|---:|---:|
| Dashboard load (ms) | 419.0 | 530.5 |
| Audit navigation (ms) | 93.5 | 144.0 |
| Decoded initial JavaScript (bytes) | 669,967.0 | 581,188.0 |
| Approximate JS heap (bytes) | 5,503,961.5 | 6,028,677.5 |

Initial script bytes fell 13.3%. Median load, navigation time and heap increased in the paired test. Earlier unpaired sets varied widely, including a 478 ms initial baseline and a 701 ms final run. Keep the regressions open for profiling.

The initial byte count uses decoded scripts observed by the measurement point. It excludes lazy workspaces and differs from total build size. Load stops when Audit Centre navigation and a projects response are present. Navigation stops at the audit container. Heap is the browser's approximate used JS heap. These synthetic intervals exclude installation, user thinking and some background work.

A fully lazy Audit Centre made initial navigation slower in exploratory testing, so that workspace stays eager. Other workspaces load on demand. In scripts/report_load.py a 1,000-finding in-memory response with long paths went from about 20,477 elements to 8,477 by mounting detail only when expanded. Three-run median render times were 557 ms before and 474 ms after. A second run during other work measured 789 ms. The DOM reduction is reproducible. Timings are too variable to claim a reliable speedup. Long-session heap growth, sustained browser overhead and animation frame rates still need profiling.

## Review materials

The source bundle includes launch/media with desktop and mobile before/after PNGs, populated audit, overview, pipeline and sample screenshots and demo.webm. The separate site includes the walkthrough and transcript. See [limitations](PRODUCT_LIMITATIONS.md), [release gates](RELEASE_CHECKLIST.md) and the [prioritized revision backlog](REVISION_BACKLOG.md). No public license was selected, no package was published and no revision phase was started.
