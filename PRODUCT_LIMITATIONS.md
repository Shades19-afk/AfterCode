# Milestone 12 preview limitations

The available branch includes static checks, ORBIT, SCOUT, TESLA, Nexus, PIXEL, BOLT, ATLAS, WATSON, Code Intelligence, FORGE and partial model management. Missing local milestones and bundles preclude the intended JUDGE, Docker, ECHO, Prompt vs Product and live GitHub workflows. The new npm, editor and MCP previews are deliberately limited. See [evaluation](FINAL_EVALUATION.md).

The overview covers registered audits and their retained evidence. Unlinked targets remain in Report Centre. Notes and Git paths are manual review context. Use explicit approved assertions for executable expectations. Stop and replay controls vary by engine. Standalone visual and performance jobs have no per-run stop endpoint here. Use the integrated audit for cancellation. Model-generated proposals remain unverified. The browser demo exercises a supplied correction to one synthetic behavior. No field reliability or human usability claim follows.

---

# Product usability and limits · 5D

## Measured onboarding

This was a scripted first visit in headless Chrome with an empty temporary database and fresh browser context. It measures the interface and local machinery. No first-time human participated.

| Check | Recorded observation |
| --- | --- |
| Installation | Python requirements already present, 3.32 s to verify offline. npm ci installed 34 packages in 55.98 s with local cache preferred. A static build took 17.08 s. |
| First useful result | Three actions from the workspace. Open Audit Centre, choose Use built-in sample, then Start audit. No field entry or cloud setup. Four warnings were visible 2.50 s after navigation began and 1.625 s after submit. |
| Startup | 4.593 s from starting the local test server through browser launch and first findings. This excludes dependency installation. |
| Responsiveness | 703 ms to first workspace navigation, 79 ms to open the centre. No horizontal page overflow at widths 1366, 820, 390 and 320 in the checked states. |
| Memory | Peak sampled process-tree RSS 1,368.6 MiB during the whole usability sequence, including the dashboard browser, API, fixture, automation driver and test browser. |
| Recovery | An invalid folder reported the need for a local source folder. The next log-only audit completed. A stopped audit remained cancelled. Reloading a live audit reattached to progress. |
| Readability | Four sample findings filtered to one. Keyboard expansion, saved comparisons, JSON and Markdown downloads, CI log redaction and separate approval reset were checked. |

See [recorded timings](benchmarks/5d/usability.json). The initial comparison test attempted to read an in-progress export. The UI now limits exports to settled reports. A control race briefly exposed the previous audit's stop action. It now requires the current queued or running record. The first complete check also exposed a Windows process transport warning on cancellation during launch. After coordinator cleanup changes, a separate successful rerun measured 2.094 s from navigation to findings and 1,262.4 MiB peak with no pipe warning. These are small samples. The dashboard remained a production build during testing.

    .\.venv\Scripts\python.exe benchmarks/5d/browser_check.py

## Friction and boundaries

- A source checkout still needs Node to build the static dashboard. The Python CLI and a built dashboard do not require Node at runtime. The available version was Node 26.14. Node 24, a clean offline install and the Windows batch launcher were not verified. The Starlette TestClient transport warning remains.
- A meaningful business audit takes more setup than the sample. Save a scenario in Test Library, save a rule in Nexus on this browser, select the workflow, read it and approve it again here. Editing the scenario invalidates the previous rule. The app can display a reviewed contract on desktop only. Mobile action and action-time performance checks remain separate native tools.
- Quick, Standard and Comprehensive are editable presets. A complete audit indicates that selected areas were tested. It does not mean there are no findings. Skipped input, unsupported coverage, incomplete evidence and warnings must be reviewed individually. A tested area can still contain unsupported subchecks such as missing PIXEL references or missing browser observers. The interface reports individual contexts and aggregate probe counts, not every possible application path.
- Discovery drafts are summarized without untrusted target names. Use Auto Test for full review. User-provided exact strings can falsely fail both variants. Two of the four SCOUT text or state workflows did so. Warnings can overlap. Issue links establish possible relationships only. Fingerprints depend on native codes, locations and profiles. Moving a marker or changing a locator may change identity. Similar same-rule log entries can group together.
- Native records and screenshots can contain visible application data. The integrated export retains local evidence pointers, counts, rule summaries and hashed source locations. Individual browser reports have their own shorter retention windows. PIXEL geometry is available through the original marked capture. An expired link cannot be reconstructed from the audit summary.
- Local contexts do not reset server data. Even a GET can have side effects. The UI cannot determine whether two supplied targets really represent the same application. A log-only history without a project can mix unrelated investigations. Select a project to separate scopes.
- Stop is cooperative and may wait for driver launch, in-flight operations or cleanup. The shared browser executor limits concurrency. Audit time excludes queue wait. Completed area checkpoints survive restart. Interrupted in-flight work requires explicit resubmission. A server crash was simulated with an orphaned checkpoint in tests, not by killing a real developer process.
- The benchmark uses small local HTML apps with co-occurring faults. Logs and project manifests are synthetic. Browser timing includes routing costs. No production site, physical device, media export, authenticated backend, remote integration or independent human adjudication was tested. See [real-world validation](REAL_WORLD_VALIDATION.md).
