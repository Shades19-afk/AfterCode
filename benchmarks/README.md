# AfterCode 4C evaluation protocol

This package measures the frozen SCOUT and TESLA engines against local, synthetic applications. The 30 workflows each appear in one defective variant and one healthy variant. Other faults remain present in both pages. No test uses a payment system, remote data, production credentials or a third-party app.

## Run from PowerShell

From the repository root with Python 3.12 and Chrome installed, use a separate virtual environment or reuse the project environment. Skip creation if it already exists.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r benchmarks\requirements.txt
    .\.venv\Scripts\python.exe -m playwright install chromium

The independent oracle uses installed Chrome. SCOUT uses its installed Chromium binary if available and otherwise falls back to Chrome. The published run used installed Chrome. To match that configuration in a fresh environment with Chrome, omit the Chromium download.

To check the stored measurements without launching any test application, run the following.

    .\.venv\Scripts\python.exe -m unittest benchmarks.test_score -v

For a fresh run, first copy the existing results directory elsewhere if you want to preserve the prior evidence. These commands overwrite matching result files. Use a clean checkout with the engine files matching [frozen.json](frozen.json).

    .\.venv\Scripts\python.exe -m benchmarks.automatic
    .\.venv\Scripts\python.exe -m benchmarks.assisted
    .\.venv\Scripts\python.exe -m benchmarks.oracle
    .\.venv\Scripts\python.exe -m benchmarks.score
    .\.venv\Scripts\python.exe -m unittest benchmarks.test_score -v

Do not score if a command fails. Fix harness problems separately and disclose any rerun. The historical first-oracle.json records a failed control experiment and is retained for audit. The active oracle reproduces that comparison alongside a two-click probe. Parameter choices and defect assignments remain fixed. Timing and ephemeral ports will vary.

## Explore the fixtures

Run one of these commands per terminal. Open the matching address at http://127.0.0.1:4180/, http://127.0.0.1:4181/ or http://127.0.0.1:4182/. Replace a with b for the counterpart. Use a fresh browser context for each check because some workflows use localStorage.

    .\.venv\Scripts\python.exe -m benchmarks.server store a --port 4180
    .\.venv\Scripts\python.exe -m benchmarks.server tasks a --port 4181
    .\.venv\Scripts\python.exe -m benchmarks.server console a --port 4182

| App | Workflows 1 through 10, in order |
| --- | --- |
| Clay & Loom | Bag subtotal, availability filter, ascending price order, page two, discount, no search results, single saved piece, recommendations finish, mobile width, minimum quantity |
| Daybook | Create and reload, single weekly entry, completion, rename, archive, group filter, retry sync, insights, required title, personal tab |
| Beacon | Region seats, annual estimate, digest retention, team display, invalid billing address, mobile menu, analytics retry, keyboard dialog, activity pagination, empty member state |

The apps use card rendering, a mutable task list with local persistence, and a responsive dashboard grid respectively. Each is served in memory on loopback. Only the application routes and a synthetic health response are served. No benchmark files are exposed as static assets.

## Separation and sampling

1. Before creating fixtures, SHA-256 digests of the 13 SCOUT and TESLA Python source files were recorded with LF-normalized newlines. The measurement wrapper checks the manifest before and after each pass. A changed file set or digest aborts scoring.
2. The server selects five defects per variant using the fixed randomized [assignment key](truth.json). The nth letter identifies the defective variant for workflow n. The engine receives a loopback URL on a temporary port. It receives no app name, answer key, evaluator selector, seed identifier or expected outcome. The fixtures and evaluation were authored in the same project. This is engine-blind, with no claim of independent third-party authorship.
3. The automatic driver uses all six discovery profiles and a generic execution policy. It approves only fully inferred normal-profile cases and inferred dialog, mobile menu, required, invalid and short-input probes. This policy avoids running every equivalent profile. There is one entry page, desktop and mobile discovery, a 200-step reservation budget, a 300-second limit per phase, 2,400 ms action timeout and one optional repeat. Two app workers can run concurrently. Both phases are restricted to these reviewed synthetic fixtures.
4. [rubric.py](rubric.py) joins recorded plans to workflows using action kind and accessible name. It specifies the healthy business contracts. The automatic driver does not import this rubric. [assisted.py](assisted.py) runs existing action sequences with additional assertions downstream in SCOUT. Examples include checking a rendered list before resetting a control and reading a setting after reload. Some checks extend beyond a single dashboard text expectation. No missing interaction is hand-written to rescue an absent plan. No assisted expectation is sent to TESLA.
5. The oracle resets context for each case and uses separate Playwright probes, independently of TESLA. It compares the resulting application behavior to the key after observation. [score.py](score.py) joins the results only once both passes are recorded. The assisted column reuses the automatic observation for the 22 case instances without an augmented run. It is a hybrid comparison, not a second independent discovery sample.

## Evidence

- [metrics.json](results/metrics.json) contains overall and per-application metrics. [cases.json](results/cases.json) records each mode, variant, assigned truth, probe, timing, verdict, repeat result and run IDs.
- [misses.md](results/misses.md) gives the individual explanations for all missed confirmations.
- Files named auto-APP-VARIANT.json contain recorded scenario templates, coverage, discovery signals and executed step results. The corresponding assisted files contain only augmented reruns. Step tuples are ID, action, status, expected outcome and actual outcome. Successful initial loads are omitted. Run IDs identify records in these JSON files. The temporary database and media are discarded.
- [oracle.json](results/oracle.json) contains the independent Chrome version, observed healthy booleans and task double-click geometry. [first-oracle.json](results/first-oracle.json) preserves the initial disagreement.
- The [automatic](results/automatic-environment.json) and [assisted](results/assisted-environment.json) environment records include wall time and sampled runner-plus-descendants resident memory. They exclude unrelated processes and the separate oracle.

See [EVALUATION.md](../EVALUATION.md) for metric definitions and [LIMITATIONS.md](../LIMITATIONS.md) for interpretation.
