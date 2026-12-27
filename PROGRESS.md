# Handoff

## Milestone 5B - PIXEL visual testing

Visual Testing now runs configurable viewport matrices in a single SCOUT browser with isolated contexts, the shared worker pool and separate approval for disposable workflow replays. It reuses saved SCOUT and TESLA scenarios and the Nexus text probe. Includes local axe-core, geometry, keyboard, motion and state observations, marked evidence, versioned reference approval, pixel differences, slider comparison and JSON and Markdown exports. See PIXEL.md for setup, storage, interpretation and the paired evaluation.

Windows with Python 3.12.10, Node 26.14 and Chrome 159 headless passed 45 application tests (40 existing and 5 new), three benchmark checks and the frozen 4C verification. Ruff lint and format, mypy, pip check, sample CLI, npm ci, Prettier, production build and TypeScript passed. Browser checks covered sample scans, keyboard use, capture, approval, two reference versions, reload, diff, slider, issue navigation, both exports, repeated saved workflow with Nexus text expectation and the approval controls. Checked dashboard widths 320, 390, 820 and 1366.

16 local synthetic captures covered 28 behaviours. Detected 54/54 seeded viewport cases with 22 confirmed and 32 warnings, zero observed false positives and 10 manual review groups. Including warnings, precision and recall were 100% on this suite. Runtime 42.77 s and sampled peak process tree RSS 674.4 MiB. No external apps or physical devices tested. Manual review is still required for accessibility, intentional layout, dynamic content and transient states. Screenshots retain visible data outside masked elements. The batch launcher was not executed. Next milestone 5C has not started.

## Milestone 5A · reviewed Nexus expectations

Saved TESLA and SCOUT scenarios support eleven developer-approved outcome checks. Open NEXUS.md for the ticket demo, field requirements and evaluation. The browser stores one rule per scenario. No inference changes, new database schema or cloud dependencies. Desktop only. Explicit IDs and complete data are required. Direct SCOUT reruns do not carry rules. Use Nexus to rerun a business check.

Linux verification used Python 3.12, Node 24 and Chromium 158 headless with system FFmpeg for video. Passed 40 unit and integration tests, three frozen-score checks, Ruff, mypy, production build and TypeScript. Tested rule saving, reload, approval, moving-button result and the dashboard at widths 1366 and 390. Windows and external projects remain unverified. The published 4C baseline was reproduced in a separate copy. See NEXUS.md for the separate paired tests. Next is 5B.

## Milestone 4C complete — independent application validation

The [4C research report](EVALUATION.md) supersedes the 4B demo as the current cross-application evaluation. All 13 SCOUT and TESLA source files remained frozen. Three new local applications provided 30 seeded defects and 30 healthy counterparts. No authorized AFTERFRAME or DocuMind target was available. External generalization remains unverified.

Automatic testing confirmed 6/30 defects with three suspicions and 20 skipped cases across the full dataset. Downstream developer assertions increased confirmed detections to 24/30 with two suspicions and two skips. Confirmed false alarms were 0/21 completed healthy automatic cases and 0/30 assisted. There were 38 fully inferred scenarios among 58 eligible scenario targets. See [results](benchmarks/results/metrics.json), [misses](benchmarks/results/misses.md) and [limitations](LIMITATIONS.md).

The independent oracle initially missed a duplicate operation after a button moved. Separate clicks verified that defect. The unmodified automatic and assisted verdicts remain misses. No engine tuning or Milestone 5 work was performed.

Auto Test now provides human confirmation, rejection or inconclusive review, browser-local decision persistence, and JSON and Markdown evaluation exports. Chrome verified the end-to-end review, reload and export flows along with Projects, ORBIT, SCOUT and TESLA. All 29 existing tests and three benchmark integrity tests passed. Ruff, mypy, production build, strict TypeScript and dependency checks passed. Windows sandbox process creation failed partway through the work. Subsequent local verification used escalated tool approval. The existing Starlette TestClient deprecation warning remains.

## Milestone 4B complete — TESLA

Auto Test discovers same-origin controls and links, proposes workflows across six profiles and shows the interaction graph, review requirements, coverage and prioritized findings. Developers can edit exact visible expectations, opt into persistence checks and reproduction, run approved workflows through SCOUT, save tests and export JSON, Markdown or Playwright TypeScript. Discovery is read-only. There are no model calls or repairs.

### Measured results

The final Windows benchmark took 279.2 seconds including discovery and browser launches. See [tesla-results.json](tesla-results.json) for the run data. Each trial stores the workflow kind, profile, expectation source, first verdict, attempt outcomes and total attempt milliseconds. Counts below cover entry-page proposals only. A profile variant counts separately, and repeated fixture modes have separate plans. The benchmark selects a reviewed subset. A workflow can be checked once with a heuristic and again with a contract.

| Fixture | Inferred proposals | Need expected text | Checks run | Confirmed workflow failures | Suspicious | Passed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SCOUT broken | 9 | 4 | 7 | 2 | 1 | 4 |
| SCOUT fixed | 9 | 4 | 7 | 0 | 0 | 7 |
| Parcel desk broken | 25 | 5 | 24 | 10 | 1 | 13 |
| Parcel desk fixed | 23 | 5 | 23 | 0 | 0 | 23 |
| Held-out reading list | 6 | 0 | 6 | 2 | 0 | 4 |

Across 90 proposals, 72 had inferred checks and 18 needed input. The 67 executed checks covered 26 workflow kinds. Of those checks, 55 used inferred expectations and 12 used developer expectations. Six extra attempts brought the SCOUT scenario total to 73, excluding discovery. Both the inactive button and false-save contract failed on the initial run and all three fresh-context repeats each. SCOUT JSON and TypeScript exports independently failed the broken persistence check after reload. All 35 TypeScript specs executed against the corrected fixtures passed. The corrected benchmark modes produced zero false positives across 30 selected checks.

The 14 confirmed workflow failures include multiple ways to trigger the same issue. Counting seeded behaviors once across discovery and approved checks gives 12 confirmed defects and two warnings across 14 seeds. Seven were confirmed without supplied business text (three SCOUT resource/runtime issues, empty navigation destination, modal dismissal, tab state and the held-out disclosure). Five required supplied outcomes (button count, persistence, empty search, retry and duplicate action). Overflow and persistent loading remained warnings. The count change was suspicious even without a contract. All seeds had a signal in the combined exercise. A desktop-only first pass missed the overflow. Discovery now adds a mobile survey when that profile is enabled, which found the 150 px overflow. The held-out page was authored separately after the initial planning rules. It is a synthetic check, not an independent field evaluation.

### Validation and limits

All 29 Python tests passed, including the original 24. Ruff lint and format, mypy, dependency checks, web formatting, production export and TypeScript passed. Chrome checks covered Projects, ORBIT, SCOUT and Auto Test discovery, filtering, review, approvals, saved tests, downloads, live frames and findings at 1366 and 390 px. Windows sandbox process creation failed partway through verification. Later checks ran with escalated tool approval. The existing Starlette TestClient deprecation warning remains.

The planner favors named native controls and ARIA relationships. It cannot infer arbitrary business semantics, reliably distinguish all background operations, or clean up unknown server records. Filter and file assertions verify selection only. Reproduction is limited to opt-in browser-resettable fixtures with write requests blocked. Discovery is bounded and may miss delayed, authenticated, canvas or custom-widget interactions. Coverage is relative to discovered eligible elements. Plans expire on restart or eviction. Saved scenarios and individual SCOUT reports persist. Chrome was verified locally. Remote staging was not exercised.

## Milestone 4A complete — SCOUT

Implemented real async Playwright runs, isolated viewport contexts, a bounded server queue, pause/resume/stop, baseline checks, validated JSON scenarios, CLI testing and a project-linked scenario editor. Live Testing uses NDJSON snapshots and sampled browser frames. Reports include step evidence, events and reproduction configuration. History supports reruns, comparison, JSON and Markdown, optional filtered traces and video, retention and media deletion. Existing project and ORBIT schema versions remain unchanged.

Windows verification used Python 3.12, Playwright 1.66.1 with installed Chrome and Node 26.14. All 24 tests passed, including all 16 pre-SCOUT cases. Ruff checks and formatting, mypy, pip check, CLI sample, Prettier, Next production export and TypeScript passed. Browser checks covered project inspection, scan comparison, ORBIT, library import/edit/duplicate/export, live preview, pause/resume, report downloads, comparison, artifact deletion and cancellation at desktop and narrow widths. An early stop initially produced a Windows pipe warning. Deferring cancellation during driver startup and cleanup fixed it on repeat. A separate two-session check observed two paused jobs and a third queued, then three passes after resume.

### Synthetic demonstration results

| Check | Broken fixture | Corrected fixture |
| --- | --- | --- |
| Desktop and mobile baseline | Uncaught exception, badge 404, inventory 503 and undecodable image on each viewport. Mobile overflow warning of 150 px. | 18 of 18 steps passed |
| note.json | Missing count change after click | Passed |
| profile.json | Success appeared but the name was missing after reload | Passed |
| inventory.json | Stock ready never appeared | Passed |
| control.json | Passed | Passed |

All six seeded defect types were observed across the combined checks. The baseline alone missed the inactive button and false save. Those required explicit interactions and assertions. The control's initial label mismatch was corrected in the demo, then both modes passed. Tablet navigation, execution budget, timeout, strict origin and write restrictions, CLI exit codes, screenshots, trace, video and retention were also exercised.

Known limits include viewport-only mobile emulation, a short baseline observation window, heuristic layout and accessibility warnings, and sampled frames. Hidden or delayed failures can escape detection. Traces are action-only and video can expose visible data. Use disposable synthetic apps. Headed mode, bundled Chromium, Firefox, WebKit and remote staging were not verified. Starlette's existing TestClient warning remains. The Windows sandbox account stopped launching processes during validation, so later local builds and tests ran with escalated tool approval.

## Milestone 3 complete — ORBIT

Added 22 deterministic rules, bounded UTF-8 and Actions ZIP import, redaction, evidence and source references, correlation, confidence explanations, remediation and verification. The Pipelines dashboard supports paste, file selection, drop, investigation history, stage status, both explanation modes, severity filters, search, copy and JSON/Markdown export. SQLite v2 preserves projects and runs. The CLI accepts a path or stdin through `python -m aftercode diagnose - --json` and remains stateless.

Windows validation used Python 3.12 and Node 26.14. All 16 unit/API/CLI tests passed, including the eight existing tests. Ruff lint and format, mypy, pip check, CLI sample, Prettier, production export and strict TypeScript passed. Headless Chrome checked project scans and comparisons, paste, file upload, invalid binary input, drag-and-drop, mode and severity switching, keyboard evidence expansion, search, clipboard, both downloads and history across reload at 1366 and 390 px.

The 31 labeled failure fixtures in tests/test_orbit.py matched the expected first rule and original evidence line/excerpt in 31 of 31 cases. Of these, 27 yielded probable primary failures, three had insufficient evidence and one showed termination only. Four explicit successes and three inconclusive control logs also matched. Separate checks covered malformed input, redaction, size limits, archive handling and migration. These are synthetic regression results. Real-world classification accuracy is unknown.

Limitations include heuristic grouping, stage inference and secret filtering. Review sensitive data before import. The dashboard saves sanitized lines locally. No runner, AI calls or source changes. Node 24 and the batch launcher remain untested. Starlette still warns about the existing TestClient transport.

## Milestone 1
Phase 1 works. FastAPI, SQLite, CLI, two deterministic inspectors, Next.js static dashboard and sample. No AI calls, browser testing engine, CI execution or automatic fixes yet.
Linux validation covered six unit/API tests, Ruff, mypy, strict TypeScript, production build and a Chromium sample scan, reload, filtering, rerun and page widths of 390 and 1366. Windows launcher remains untested.

## Milestone 2 complete
Restored the Python files to the aftercode/ package expected by the launcher and tests. SQLite schema version 1 imports each nonempty legacy report once. Completed dashboard/API scans append a run and update the latest report atomically. The CLI remains stateless.

GET /api/projects/{key}/runs lists newest first. GET /api/projects/{key}/compare?before=1&after=2 compares two ordered run IDs from one project. The dashboard defaults to the latest pair. Warnings match by agent, check and exact location, ignoring timestamps. Moving lines can change identity. Missing warnings on partial follow-ups are unverified. The log and JSON export still show the latest scan.

Windows validation passed with Python 3.12 and Node 26.14 (Node 24 untested). Eight tests cover migration, repeated scans, TODO removal, partial coverage and project isolation. Ruff lint and formatting, mypy, pip check, CLI sample, npm ci, Prettier, production export to web/out and TypeScript passed. Headless Chrome verified the sample, four-issue filter, JSON export, reload, reruns, pair selection and keyboard expansion at desktop and mobile widths. Starlette warns about future TestClient httpx support. The Windows batch launcher remains untested.

Build execution remains separate and consent-gated.
