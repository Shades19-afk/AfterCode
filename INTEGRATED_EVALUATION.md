# Integrated evaluation · 5D v1

**AfterCode distinguished 16 of 40 seeded defects from their healthy counterparts with confirmations alone.** Including heuristic warnings raised that count to 35. Two additional pairs lacked completed healthy controls. Two more pairs raised the same alarm on both variants. Each of those last two pairs counts as a true positive and a false positive each under the locked per-variant scoring rule. They are not evidence of discrimination.

Four synthetic apps supplied 40 defect and control pairs. The author of the product work also wrote the fixtures and evaluation. This is an internal transfer check. No authorised real app was available. See [AFTERFRAME scope](REAL_WORLD_VALIDATION.md), [product limitations](PRODUCT_LIMITATIONS.md) and [reproduction instructions](AI_BASELINE.md). The 4C, Nexus, PIXEL and BOLT results remain separate.

## Design

The 49 engine and dependency files were sealed before application construction. A second seal covers seven design files including the scorer. Each application has two variants and ten contracts. Five contracts fail on each side. Independent browser, metadata, timing and log probes agreed with all 80 assignments before scoring. The oracle and assignment key stay outside the detection code. The first validation and the scored run's [oracle](benchmarks/5d/results/oracle.json) were separate invocations. The local applications use reserved disposable records, temporary projects, CI text and random loopback ports. No target scripts were run from manifests.

- **A · Automatic** uses Atlas, Sherlock, supplied synthetic CI logs in Orbit, SCOUT baseline, read-only TESLA generation, PIXEL and BOLT on desktop and mobile. TESLA generated 77 drafts. No generated interaction was approved in this arm.
- **B · Developer-assisted only** isolates 13 reviewed desktop workflows on both variants. Nine use Nexus and four use SCOUT assertions. The 27 other requirements have no developer-only probe. All 26 planned executions completed.
- **C · Combined deterministic** joins A and B once per requirement and variant, reusing observations. It represents coverage of the full suite with human requirements. It is not a third independent trial.
- **D · Contributions** restricts C to each evidence producer. Nexus uses SCOUT for execution and TESLA uses the SCOUT survey. Attribution describes recorded signals, not the effect of removing a runtime dependency.

Each first execution is scored once. A matching confirmed finding is positive for the strict measure. Inclusive scoring also counts matching warnings and suspected causes. Unrelated alerts do not count as detections or false positives for that contract. All missed defective cases count against recall. Healthy skips and missing evidence are neither passes nor true negatives. Precision = TP / (TP + FP), recall = TP / 40, F1 = 2TP / (2TP + FP + FN). Coverage counts completed mapped probes, including narrow probes. See the [predeclared rules](benchmarks/5d/protocol.md), [case records](benchmarks/5d/results/cases.json) and [metrics](benchmarks/5d/results/metrics.json).

## First pass

| Arm | Threshold | TP | FP | FN | TN | Precision | Recall | F1 | Reproduced positives |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Confirmed | 5 | 0 | 35 | 25 | 100% | 12.5% | .2222 | 5/5 |
| A | Including warnings | 26 | 0 | 14 | 25 | 100% | 65% | .7879 | 26/26 |
| B | Confirmed | 13 | 2 | 27 | 11 | 86.67% | 32.5% | .4727 | 15/15 |
| B | Including warnings | 13 | 2 | 27 | 11 | 86.67% | 32.5% | .4727 | 15/15 |
| C | Confirmed | 18 | 2 | 22 | 36 | 90% | 45% | .6000 | 20/20 |
| C | Including warnings | 39 | 2 | 1 | 36 | 95.12% | 97.5% | .9630 | 41/41 |

| Arm | Mapped coverage | Skipped defective / healthy | Inconclusive defective / healthy | Median | p95 | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 51/80 (63.75%) | 13 / 13 | 1 / 2 | 20.305 s | 22.422 s | 660.2 MiB |
| B | 26/80 (32.5%) | 27 / 27 | 0 / 0 | 14.633 s | 18.375 s | 647.4 MiB |
| C | 77/80 (96.25%) | 0 / 0 | 1 / 2 | 35.039 s | 39.672 s | 660.2 MiB |

All 80 mapped states and rule sets per arm matched on one fresh repeat, including skips and both false positives. This is short-run consistency. It does not establish long-term reliability. Block durations include serving and cleanup per variant, eight blocks per arm. Median uses the midpoint, p95 the nearest rank (the maximum here). C sums paired sequential durations and takes the larger observed peak. Initial A and B totals were 164.766 s and 121.610 s. Repeats took 149.891 s and 104.718 s. Sampling at 125 ms includes browser descendants and the driver. Shared pages may count twice, and sampling can miss short peaks. Other local tooling ran during parts of the repeat.

## D · Individual contributions

Entries show confirmed / inclusive results. Incremental counts use the order below. Exclusive counts remove one evidence producer from the union. Times are median / p95 stage ms. Shared stages overlap and do not sum to wall time. Engine-specific coverage, precision, recall, F1, missing cases, repeat counts and exact issue IDs are in the metrics file under D.

| Engine | TP | FP | Incremental | Exclusive | Stage ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Atlas | 0 / 4 | 0 / 0 | 0 / 4 | 0 / 3 | 16 / 31 |
| Sherlock | 0 / 1 | 0 / 0 | 0 / 1 | 0 / 1 | 15.5 / 31 |
| Orbit | 0 / 4 | 0 / 0 | 0 / 3 | 0 / 3 | 16 / 16 |
| SCOUT | 5 / 8 | 2 / 2 | 5 / 8 | 5 / 6 | 3250 / 4281 |
| TESLA | 0 / 1 | 0 / 0 | 0 / 1 | 0 / 1 | 3203 / 3329 |
| Nexus | 9 / 9 | 0 / 0 | 9 / 9 | 9 / 9 | 3343.5 / 4406 |
| PIXEL | 4 / 8 | 0 / 0 | 4 / 6 | 4 / 6 | 3843.5 / 4063 |
| BOLT | 0 / 7 | 0 / 0 | 0 / 7 | 0 / 7 | 3062.5 / 3344 |

Atlas and Orbit both flagged the missing build entry. SCOUT and PIXEL overlapped on appointment overflow and the document format label. The union counts each once. Orbit diagnoses and performance heuristics stay warnings. No explicit performance budgets were supplied to this suite.

## Misses and interpretation

| Application | Combined confirmations / 10 | Including warnings | Missed confirmations |
| --- | ---: | ---: | --- |
| Appointment booking | 5 | 9 | Overflow, capacity latency, banner shift, build configuration and hours link |
| Expense management | 4 | 10 | Missing label, duplicate request, script size, lockfile, compile log and tax stub |
| Inventory | 5 | 10 | Touch area, overscaled plan, startup task, conflicting locks and missing environment configuration |
| Document processing | 4 | 10 | Keyboard reachability, reduced motion, transfer size, blocking stylesheet, dependency conflict and test script |

The scoped Nexus probes distinguished all nine assigned pairs, including the visible save followed by a failed reload and disagreement between stock API and table. They received explicit expectations, operands and stable IDs. No autonomous business inference was measured.

The wrong UTC conversion and wrong preview filename triggered on both sides. The reviewed assertions looked for standalone text, while the page displayed longer strings. The expected strings also omitted the actual time and file. The signal was an exact-text failure, not proof of either underlying defect. The raw scores above retain both false alarms. The paired distinction uses the additional requirement that the healthy side complete without the signal.

One seeded defect had no inclusive signal. The appointment banner displacement shared a variant with malformed capacity data. SCOUT recorded an exception and both BOLT samples were inconclusive. The corresponding healthy latency check was also inconclusive. The healthy expense tax control shared an oversized script that exceeded Sherlock's inspection limit. These three cases explain the coverage gap. The locked scoring rule allows incidental unrelated warnings to go unscored, so these are contract-level rates, not the precision of every alert in the product.
