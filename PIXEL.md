# PIXEL · Visual Testing

## Run locally

Use Python 3.12 and Chrome or the Playwright Chromium build. Start-AfterCode.cmd installs the new Python dependency. Rebuild an existing dashboard once after updating the source.

    npm.cmd --prefix web ci
    npm.cmd --prefix web run build
    .\Start-AfterCode.cmd

Open http://127.0.0.1:8765 and choose **Visual Testing**. Start a disposable app separately. Enter its loopback URL without credentials, query or fragment. For authorised staging only, configure exact comma-separated origins in AFTERCODE_STAGING_ORIGINS before starting AfterCode. Do not point this at production. Even a GET or focus event can have side effects.

1. Choose any combination of mobile, tablet, laptop and desktop. Edit widths and heights in CSS pixels. Widths through 820 px emulate touch. The browser uses a desktop Chromium engine at device scale 1.
2. Page load uses SCOUT's read-only method filter and same-origin routing. To inspect a later state, select a saved SCOUT or TESLA workflow. Review every action and approve disposable execution once per selected size. A separate choice authorises replay twice in the same context. Workflows already containing double clicks require repeat approval and execute as listed. Rotation is excluded to keep dimensions fixed.
3. Optionally require horizontal fit or exact final text at a unique ID or test ID. PIXEL reuses the Nexus text probe. Busy, ambiguous or missing targets make the capture incomplete. Inspect highlighted evidence and filter by severity, category or classification. Rectangles entirely outside the screenshot are projected to the nearest edge. Tab warnings use the focused frame.
4. Inspect each current image before approving it as a reference. Repeat with the same URL, workflow and size. Baselines are immutable and versioned per combination. Compare historical versions manually using the slider or side by side. The automated diff always references the version recorded at capture. Magenta pixels exceed the configured maximum absolute RGB channel delta. The change budget is a percentage of unmasked pixels. Both thresholds use strict greater-than. Approve ignored rectangles for this run using semicolon-separated x,y,width,height values relative to each viewport. Overlaps count once. A fully excluded comparison is incomplete.
5. Export JSON or Markdown. Evidence links resolve through the local server while the capture is retained. Screenshots remain in the local SQLite database. The most recent 20 runs and all approved reference PNGs persist. Password fields, credit card autocomplete fields and data-private elements are masked. Ignore rectangles affect comparison only. Screenshots may expose other visible data. Use synthetic accounts and inspect exports before sharing.

## Interpretation and limits

Complete describes execution. Check confirmed findings, warnings and the manual review list separately. Confirmed includes failed developer expectations, exceeded visual budgets and definite violations of the selected axe rules. A changed render may be intentional. Heading order and geometric observations are warnings. Custom focus indicators, spacing exceptions, motion and overlays need human judgment.

The runner uses SCOUT's shared worker pool with a ceiling of two, one browser per matrix, new isolated contexts per size and a 90 second budget. It waits for fonts and animation frames, hides the caret and disables animations during capture. Dynamic timers, video, OS rendering and network differences can still affect comparisons. Blocked resources can leave incomplete captures. PIXEL samples the final visible viewport, up to 3,000 DOM elements for geometry, six Tab stops, 100 animations and five qualifying buffered layout shifts. It inspects expanded mobile controls with aria-controls, centre hit tests and observable state markers. Closed menus, transient states, focus traps, complex composites, shadow trees, frames, screen readers and real devices need further review. It cannot certify accessibility.

The vendored axe-core 4.14.1 distribution includes the original minified script, MPL license and third-party notices under aftercode/pixel/vendor. The selected rule IDs are in aftercode/pixel/issues.py. No runtime CDN or external AI service is used.

## Paired synthetic evaluation

    .\.venv\Scripts\python.exe -m pip install -r benchmarks\requirements.txt
    .\.venv\Scripts\python.exe -m examples.pixel.measure

The runner serves disposable pages on loopback, uses temporary storage and scores exact rule and element ID pairs. Only the scorer receives labels. Each bad page has a corresponding healthy page. All variants use the horizontal fit contract. Intentional exceptions include a horizontal timeline, titled ellipsis, pointer-transparent layers and animation respecting reduced motion. Incorrect reports on either variant count as false positives. Incomplete runs stop scoring. The cases are synthetic and share components across viewport sizes. Results describe this suite only.

Measured on Windows, Python 3.12.10 and headless Chrome 159.0.8154.113 at 390 × 844 and 1440 × 900. Four page pairs cover 28 behaviours, including two mobile-only cases, for 16 captures and 54 paired checks.

| Measurement | Result |
| --- | ---: |
| Matching findings on seeded cases | 54 / 54 |
| Confirmed / heuristic | 22 / 32 |
| False positives / missed | 0 / 0 |
| Healthy counterparts without a matching alert | 54 / 54 |
| Precision / recall including warnings | 100% / 100% |
| Seeded cases confirmed automatically | 40.7% |
| View-specific manual review groups | 10 |
| Wall time | 42.77 s |
| Peak sampled process tree RSS | 674.4 MiB |

The 100% figures measure detection with warnings included. Manual review groups are unscored. Summed resident memory sampled every 100 ms includes Python, Playwright and browser subprocesses, can double-count shared memory and can miss short peaks. This benchmark excludes startup of the fixture server. Separate tests exercise image thresholds, masks, repeated actions, approval history, unavailable evidence and browser exports.
