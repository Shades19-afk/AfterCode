# Nexus · check the outcome of a browser workflow

A ticket desk shows **Done** after quoting 40 for two tickets at 21. The screen changed, so an ordinary feedback check passes. A subtotal rule checks the amount and shows the expected 42 beside the observed 40. You supply the formula and map the fields.

## Run the demo on Windows

Start with the existing AfterCode environment in the repository root. Build the dashboard once after switching branches. Stop any older server first.

```powershell
npm --prefix web ci
npm --prefix web run build
.\.venv\Scripts\python.exe -m aftercode serve
```

In another terminal, run the disposable local application.

```powershell
.\.venv\Scripts\python.exe -m benchmarks.nexus_transfer --serve
```

1. Open [AfterCode](http://127.0.0.1:8765) and go to Auto Test. Discover http://127.0.0.1:4195/estimate/x using the normal profile. Save the Continue workflow to the Test Library. Alternatively create a Test Library scenario with the same URL and a single click by button role named Continue.
2. Open Nexus, choose that scenario, then choose **Quantity × unit price**. Use the following element IDs.

| Result | Quantity | Unit price | Tolerance |
|---|---|---|---|
| quote | tickets | face | 0 |

3. Review the steps, save the rule and approve the run. Expect a failed final step with expected 42 and observed 40. Open the evidence or export the report.
4. Repeat on http://127.0.0.1:4195/estimate/y with the same rule. Expect a pass. Stop both processes with Ctrl+C.

## What a rule means

Run only on authorized disposable environments with synthetic data. Each run opens a new browser context. SCOUT captures screenshots, scenario data and sanitized events. Treat those files and any exports as potentially private. Saved rules are browser-local and are tied to the project, scenario ID and exact saved scenario. Export the rule separately when sharing a workflow. Imported rules require review and explicit execution.

Every run executes one rule on desktop after successful steps. A previous failure stops the workflow before the Nexus comparison. Read the final step to distinguish failures. Select page load or a completed step for the before snapshot. Use a wait for a visible completion signal when actions are asynchronous. For a moving double-click target, opt into two separately located clicks. This changes the gesture and is appropriate only for repeatable test actions.

| Check | Input and scope |
|---|---|
| Counter | Two nonnegative whole numbers and an expected signed change |
| Subtotal | Plain decimal values, without currencies or grouping. Excludes tax, fees and discounts. Absolute tolerance |
| Filter | Exact text, including case, and matching record IDs |
| Sort | Numeric or Unicode text order with unchanged membership and field values |
| Restore membership | Compare ID counts with a captured original set |
| Create, delete | Exactly one specified ID added or removed |
| Update | Selected record existed before and ends with the specified field text |
| Saved after refresh | Capture immediately before refresh. Only optional wait steps may follow. Compares one record field |
| API matches table | One observed same-origin fetch or XHR matching the path, excluding query. Successful uncompressed JSON array with Content-Length up to 64 KiB, id and a scalar field on each row. No extra requests |
| Deadline | Exact visible text sampled after the final step. Specify 200–10000 ms. A missing target or ambiguous observation is inconclusive |

Use unique HTML id or data-testid values. Tables require a complete, stable, visible HTML tbody, one-based columns, unique starting keys and at most 200 rows. Hidden, paginated or virtualized data can invalidate the comparison. Input values are read only for number controls. Do not use the check for localized currencies, partially loaded tables or complex merged cells. No model, source edits or automatic business rule discovery are involved.

## Evaluation

The 13 frozen files and original 4C records were preserved. The automatic, assisted, oracle and scoring commands were rerun on a separate copy with Linux headless Chromium 158. The oracle launch was adjusted in that copy to select Chromium instead of installed Chrome. Automatic detection remained 6/30 with 20 skips. Assisted detection remained 24/30 with two skips.

The new local inventory fixture tests 11 approved contracts, one intentionally broken and one healthy version each. All 22 matched. The initial run matched 20/22 because two clicks created duplicate completion markers and the strict wait could not finish. The fixture now emits one completion marker. The checks still require both activations for the count rule.

A second synthetic ticket app ran the same TESLA proposal twice per case, first as generated and then with a developer-authored Nexus rule. Timings are single-run execution milliseconds, excluding discovery. They are illustrative.

| Workflow | Variant | Expected | TESLA feedback | Nexus outcome | TESLA ms | Nexus ms |
|---|---|---|---|---|---:|---:|
| Reserve | x | Healthy | Verified | Pass | 773 | 822 |
| Reserve | y | Broken | Verified | Fail | 758 | 784 |
| Estimate | x | Broken | Verified | Fail | 785 | 756 |
| Estimate | y | Healthy | Verified | Pass | 773 | 762 |
| Zone | x | Healthy | Verified | Pass | 752 | 762 |
| Zone | y | Broken | Verified | Fail | 780 | 769 |
| Arrange | x | Broken | Verified | Fail | 757 | 832 |
| Arrange | y | Healthy | Verified | Pass | 787 | 758 |

All eight generated workflows checked for visible feedback. Automatic recall was 0/4 for these business defects, precision undefined because there were no positive classifications. With supplied rules, precision and recall were both 4/4. Neither mode flagged a healthy case or skipped a workflow. These examples were written in this project, deliberately change the interface on both variants and have explicit stable identifiers. They do not measure real application accuracy, improve automatic inference or justify pooling results with 4C.

Reproduce from the project root with a configured Playwright browser.

```powershell
python -m unittest discover -s tests
python -m unittest benchmarks.test_score
python -m benchmarks.nexus_pairs
python -m benchmarks.nexus_transfer
```
