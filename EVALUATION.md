# Milestone 4C · Independent application evaluation

**The frozen engine confirmed 6 of 30 defects automatically. With developer-supplied business assertions, the combined evaluation confirmed 24 of 30.** Both modes recorded zero confirmed false positives. Automatic execution covered only 21 of the 30 healthy cases. Nine healthy cases were skipped.

This benchmark tests transfer to three newly authored local applications. The fixtures are synthetic and the evaluation was conducted within this project. AFTERFRAME and DocuMind were not available as authorized running targets. No external application was tested.

## Results

| Measure | Automatic only | Developer-assisted |
| --- | ---: | ---: |
| Confirmed defects | 6/30 | 24/30 |
| Missed confirmations | 24/30 | 6/30 |
| Precision | 100% (6/6) | 100% (24/24) |
| Recall | 20.00% | 80.00% |
| F1 | 0.3333 | 0.8889 |
| False-positive rate, completed healthy cases | 0/21 | 0/30 |
| Confirmed false alarms over all healthy cases | 0/30 | 0/30 |
| False-negative rate, all seeded defects | 80.00% | 20.00% |
| Suspicious findings on defects | 3 | 2 |
| Defects whose narrower probe passed | 10 | 2 |
| Inconclusive results | 0 | 0 |
| Skipped, defective / healthy | 11 / 9 | 2 / 0 |
| Workflow completion | 40/60 (66.67%) | 58/60 (96.67%) |
| Matched scenario drafts | 56/58 | Same frozen drafts |
| Automatically executable scenarios | 38/58 (65.52%) | Same 38/58 |
| Instances augmented with business assertions | 0 | 38/60 |
| Same signal on one fresh repeat | 8/8 | 25/25 |
| Median initial execution | 3,460.5 ms | 4,031 ms |
| p95 initial execution | 6,235 ms | 6,640 ms |
| Measured wall time of each driver | 185.05 s | 171.91 s additional |
| Sampled peak process-tree RSS | 1,171.5 MiB | 1,174.2 MiB |

The assisted mode replays 19 developer contracts against both variants through SCOUT. It uses the original outcomes for the other 22 instances. All 18 additional confirmations came from business expectations or additional observations on existing action sequences. TESLA received no contract answers, fixture-specific selectors or label locations. Some assisted assertions, such as checking intermediate filter results, require downstream SCOUT steps beyond the dashboard's single editable expected text.

### By application

| Application | Defects | Healthy counterparts | Automatic confirmations | Assisted confirmations |
| --- | ---: | ---: | ---: | ---: |
| Clay & Loom · catalogue and cart | 10 | 10 | 1 | 7 |
| Daybook · task CRUD and persistence | 10 | 10 | 3 | 8 |
| Beacon · SaaS workspace | 10 | 10 | 2 | 9 |

The automatic confirmations covered an empty destination, a failed checkbox update, an unexpanded disclosure, an unselected tab, an unexpanded mobile menu and failed dialog dismissal. It missed wrong totals and sort order even when the UI visibly changed. The discount button produced a suspicious result until an explicit discount requirement confirmed the failure.

### How to read the metrics

- Each unit is a workflow in one variant. Each app has two visually similar variants with complementary faults. The 60 observations correspond to 30 pairs. Reproduction attempts do not add detections.
- Only a confirmed result is a positive signal. Every seeded defect without a confirmation counts against recall, including suspicious, inconclusive and skipped cases. Healthy skips are reported separately from executed negatives. Precision is TP / (TP + FP), recall is TP / 30, and F1 is 2TP / (2TP + FP + FN).
- Completion means a scored verified, confirmed or suspicious verdict. Verification can refer to a narrower condition than the business requirement. Fully inferred generation divides the number of matched executable drafts by 58 scenario targets. The two mobile-width observations come from the built-in baseline. The engine proposed 163 profile-specific drafts including duplicates and unrelated checks. The generic policy selected 58 for execution. Twenty of these were outside the scored mapping. Three additional confirmations were other instances of the same broken task checkbox and disclosure, which were counted once each.
- The reproduction denominator includes only matched signals with a repeat. It requires identical classification and failing step. The mobile overflow warning came from the baseline and had no repeat. The assisted tally includes automatic results carried forward. The 18 new confirmations all repeated once. No claim is made about long-run flakiness.
- Latency uses SCOUT's recorded duration for the first scored execution, including browser setup and cleanup. It includes the two viewport surveys for mobile width as one baseline execution per variant. Skips and retries are excluded. The median uses the midpoint for even sample sizes and p95 uses the nearest rank. The assisted timing distribution includes the unchanged automatic observations. Resource figures refer to the individual driver processes. RSS was sampled approximately every 250 ms including browser descendants. Shared memory may be counted multiple times.
- Windows 11 build 26300, Python 3.12.10, Playwright 1.66.1, installed Chrome 159.0.8154.113, 16 logical CPUs and 25,439,199,232 bytes of RAM. Two application workers ran at most. Background validation work may have affected timing. This is a local performance sample.

## Audit and failed experiment

The [source manifest](benchmarks/frozen.json) was created before fixture implementation and verified after measurement. Each application was served only on loopback. The planner saw the rendered interface and a temporary URL. The scorer joined records to the randomized assignment key after execution. The author of the fixtures also created the harness. The engine was blinded, and no external evaluator was involved.

The [initial oracle](benchmarks/results/first-oracle.json) disagreed with the key on Daybook's weekly review action. In variant B the first insertion moved the button from y=672.17 to y=733.17. A coordinate double-click inserted one row. Two individually targeted clicks inserted two. The [follow-up oracle](benchmarks/results/oracle.json) verified all 60 outcomes and retained both measurements. The fixture, engine and original assisted verdict were unchanged. The weekly-review defect remains an execution miss.

See the [workflow-by-workflow failure analysis](benchmarks/results/misses.md), [raw cases](benchmarks/results/cases.json), [machine-readable metrics](benchmarks/results/metrics.json), [reproduction instructions](benchmarks/README.md) and [limitations](LIMITATIONS.md). The earlier 4B demonstration combined baseline signals and developer contracts on a smaller dataset. Its 12/14 result is not an automatic-only reference rate for this benchmark.
