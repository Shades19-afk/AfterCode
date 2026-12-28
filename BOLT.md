# BOLT performance lab

BOLT measures one disposable loopback app at a time in a local headless Chromium session. All results are laboratory observations. There is no field telemetry, real-user percentile, synthetic score, model call, automatic fix or remote load generator.

## First run on Windows

From a source checkout, install Python 3.12, Chrome and Node for the dashboard build. Use the following in PowerShell.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    npm.cmd --prefix web ci
    npm.cmd --prefix web run build
    .\.venv\Scripts\python.exe -m aftercode serve

If Chrome is unavailable, install Chromium with `.\.venv\Scripts\python.exe -m playwright install chromium`. Reuse the built dashboard on subsequent launches. The Python CLI remains usable without Node or cloud credentials.

1. Start a separate disposable app, for example the included synthetic server with `.\.venv\Scripts\python.exe examples/scout/server.py` in another terminal.
2. Open http://127.0.0.1:8765 and choose **Performance**. Use http://127.0.0.1:4177/fixed/ as the local target. Use only plain local URLs without credentials, query strings or fragments.
3. Choose a profile and optional delay and CPU slowdown. Open **Performance budgets**. Save limits against the exact URL or a registered project. Empty fields remove limits. A run snapshots saved limits when queued.
4. Start with a single cold navigation. For comparisons select three samples and approve the repeats. Each profile and cache combination gets that many samples. Review the total before running.
5. To measure actions, save a SCOUT scenario in Test Library and select it here. Review the target, steps and possible writes. Approve them for this run. A repeated action, double click, additional cycle, device, cache pass or sample requires separate repeat consent. State in the server can persist across contexts. Use resettable data.
6. Select a metric card for sample spread, device and cache comparisons and compatible historical trends. Open a warning to inspect evidence, likely cause, recommended change and verification. Use the evidence selector for individual waterfalls, frame intervals and SCOUT steps. Repeat with identical settings after a change and choose a prior run. Export JSON for detailed observations or Markdown for review.

## What the numbers mean

* Navigation Timing supplies document response start (laboratory TTFB), DOMContentLoaded end and load event end, measured from navigation start. The guard buffers responses before fulfillment, so TTFB includes proxy and document transfer work. Browser paint entries supply FCP and the last observed LCP candidate. CLS uses the largest session window, excludes recent input, and resets at a one-second gap or five seconds. Late paints, shifts and pending work after the capture window can escape detection.
* The lab waits 550 ms after load, runs approved steps and samples after a bounded pending-request wait plus 120 ms. Long tasks, long animation frames, layout shifts and input events use browser observers where available. Input event duration is the largest observed interaction event with an interaction ID above the browser reporting threshold. The action-to-frame metric spans SCOUT dispatch, locator and automation waits through two animation callbacks. It includes automation overhead. Neither value is a field INP estimate.
* CDP supplies renderer task time as a CPU-work proxy, script execution and layout time in ms, plus used JS heap bytes. The heap metric is a point reading. Three or more increasing end-of-cycle readings with over 4 MB total growth trigger a retention suspicion. Verify after garbage collection before diagnosing a leak. Local host load and browser scheduling affect all timings.
* Frame timing comes from requestAnimationFrame timestamps. Estimated misses sum excess rounded 60 Hz intervals. Scroll smoothness measures the fraction of gaps at most 25 ms overlapping the window from 16 ms before to 150 ms after a recorded scroll. It requires a reviewed scroll step and actual movement. Callback gaps estimate scheduling disruption. Physical display drops can differ. Animation warnings require multiple long gaps and an active animation. Correlation alone cannot identify the responsible script.
* The waterfall combines the routed request ledger with Resource Timing by URL, falling back to guard timing when unavailable. The API metric uses the slowest completed fetch or XHR. Script and total transfer measure encoded body bytes, excluding headers, using Content-Length or uncompressed body size. Compressed bodies without a length leave totals unknown. Repeated GETs, distant images, large or downscaled assets, render blockers and excessive DOM size are investigation leads. Intent and unused code require review.
* Resource IDs combine request type and a shortened digest of method and URL. Match by ID, order, size and timing across samples. These are pseudonyms. Reports omit target paths, query values, page text, selectors, input values, bodies and raw exceptions. Do not use secrets. PIXEL context shows the latest complete same-URL, viewport and workflow capture available at run time. Its findings are separate observations. SCOUT action completion does not imply a Nexus outcome.

## Repetition and decisions

Each device and cache group reports the median, sample count, range and unscaled median absolute deviation (MAD). With at least three values, outliers exceed the largest of three MADs, 10% of the median and 0.00001. Outliers stay in the results. Only an explicit maximum exceeded by a fully observed median is a violation. Unknown or partial measurements cannot pass. A measured run without budgets makes no pass claim.

Comparison requires complete groups with matching measurement version, target, budget scope, Chromium version, device, cache mode, CPU rate, added delay and ordered workflow including cycle count. Sample counts may differ. Deltas are after minus before. Percentages require a nonzero baseline. Each side needs three observations for classification. The noise band is the largest of 5% of the baseline, three times the sum of the two MADs and a metric floor (0.01 CLS or 10 ms for page, paint, API and input timings). This is a heuristic. No statistical significance is inferred. Higher smoothness and cache hits are favorable. Request, node and animation counts are descriptive. New warning identities indicate newly observed symptoms. The app version, host load and server data remain the operator's responsibility.

## Boundaries and limits

SCOUT's bounded worker pool launches one browser per job. Fresh contexts use desktop 1366×768 or touch/mobile 390×844. No persistent browser data, service workers or downloads. Standard read-only navigation permits GET, HEAD and OPTIONS. Reviewed scenarios can write to the same origin. Redirects, additional document navigations, foreign origins, subframe requests, unexpected pages and WebSockets invalidate the measurement. Single-document workflows exclude rotate, screenshot, network, interrupt, refresh, back and navigate. Use SCOUT for full navigation workflows. A failed sample stops further attempts.

The cap is 12 total loads, 7 samples per group, 5 cycles, 120 total steps, 150 routed requests and 16 MiB decoded responses per sample. Size checks happen after Playwright buffers a response. This is not an OS memory sandbox. Use small trusted synthetic servers. A sample has 25 seconds and a run has 90 seconds plus cleanup. Limits on event and frame buffers protect reports. Clipping makes the sample inconclusive.

Additional delay is 0–500 ms per uncached request. CPU slowdown is 1–6× via CDP. Unsupported requested throttling stops the sample. Routing disables native HTTP caching. Each simulated warm sample can reuse only its paired cold sample's unexpired public static GET responses with explicit public, max-age=N and no Vary, Age, Set-Cookie, encoding, request credentials or range. Warm hits transfer zero payload bytes through the guard. No hits leave cache benefits unverified. There is no bandwidth model, cache revalidation or physical-device claim.

Lighthouse is optional and was unavailable locally. BOLT has no Lighthouse launcher. A separate CLI navigation would bypass the reviewed routing policy. There is no automatic package download or fallback score.

## Reproduce the synthetic evaluation

Install the existing benchmark dependencies and build the dashboard. The evaluation uses temporary databases and random loopback ports.

    .\.venv\Scripts\python.exe -m pip install -r benchmarks/requirements.txt
    .\.venv\Scripts\python.exe -m benchmarks.bolt_lab
    .\.venv\Scripts\python.exe -m benchmarks.bolt_browser
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v
    .\.venv\Scripts\python.exe -m unittest benchmarks.test_score -v

The first benchmark rewrites only [bolt_results.json](benchmarks/bolt_results.json). It measures 18 synthetic behavior pairs with three cold desktop measurements per variant. Cases cover API delay, image size, scaling, eager loading, script size, render blocking, duplicate reads, DOM size, layout shift, long tasks, script time, animation, document delay, load delay, click latency, heap growth, repeated slowdown and scroll disruption. The second command checks the exported dashboard, desktop and mobile contexts, cache hits, throttling, approval, history, reports and guarded failures.

A true positive requires a complete seeded group with the intended warning in at least two samples. Any warning on a healthy page counts as one false positive for that page. Additional co-occurring warnings on a seeded page are recorded without independent labels. Precision is TP divided by TP plus FP. Recall uses all 18 seeds. Repeatability is median relative load MAD across groups. The overhead experiment alternates six paired loads of a healthy fixture with the same guard and observation waits, with and without instrumentation. Sampled process-tree RSS includes browser, driver, fixture and Python, can count shared pages more than once and can miss peaks between 100 ms polls.

Final Windows run with Chrome 159.0.8154.113 completed 108 measurements in 176.02 s. All 18 seeds met the two-of-three detection rule, with zero flagged healthy counterparts. Case-level recall and precision were both 100% on these fixtures. No unsupported observer groups or incomplete groups were reported. The long-task seed triggered in two of three samples. Median relative load MAD was 8.09%. Sampled peak process-tree RSS was 616.6 MiB. Median paired instrumentation overhead was +7 ms (six pairs, −16 to +63 ms). Timing noise is substantial. An earlier pass measured 11.39% relative load MAD and +31 ms median overhead. These results do not estimate accuracy on external applications.
