# Limits of the 4C evaluation

The outcome is a local transfer check on controlled applications. These results do not estimate production accuracy. The engine was frozen before application construction. The same project authored the applications, benchmark and independent browser probes. No externally supplied application, authentication workflow, production transaction or third-party integration was evaluated.

## Evidence gaps

The [miss log](benchmarks/results/misses.md) covers each of the 24 automatic and six remaining assisted misses. Each entry records the actual probe or reason no probe ran, the limiting stage and whether an additional requirement was needed.

| Limitation | Consequence | Next general-purpose experiment |
| --- | --- | --- |
| Discovery depends on declared constraints | Missing quantity minimum and required-title rules removed their own probes. | Compare forms against an optional external field schema, and propose reviewed boundary tests for unconstrained fields. |
| UI changes are weak business evidence | Incorrect subtotals, wrong ordering and unfiltered lists passed narrower observations. | Support developer-authored invariants for arithmetic, ordered collections and item membership. |
| Native validity can diverge from submission behavior | A malformed billing address was invalid in the DOM but accepted by the custom submit handler. | Pair validity with a reviewed submit and assert rejection or absence of writes on a disposable fixture. |
| A coordinate double-click can miss a moving target | The second weekly-review activation never reached its intended control. | Compare a double-click with two separately resolved activations and capture how many handler events occurred. |
| Timing and layout require policy | Stalled recommendations and 226 px of mobile overflow remained suspicious. | Add explicit completion deadlines and permitted horizontal scroll regions to the application contract. |
| A visible success indication can be transient | Creation and preference changes need checks after refresh. | Let developers specify a durable state key and revisit path. Require a reset strategy before repeats. |

The ground-truth probe was refined to check two separate activations. No proposed detection improvements were implemented. Test future changes against a newly authored, held-out application set with locked labels and a predeclared scoring rule. Keep this dataset as a regression suite.

## Interpretation and operational limits

- The dataset is small and balanced by design. A perfect observed precision on six automatic positives has substantial uncertainty. Nine healthy workflows were never exercised automatically. Zero confirmed false alarms does not establish zero risk.
- Both variants contain several independent defects. Co-occurring failures can mask one another. The oracle checks each contract in a fresh browser context. The two variants share page structure, so their outcomes are correlated.
- The action selection policy is fixed for this study. The benchmark scores one mapped probe per workflow. A discovery warning, secondary symptom or alternate profile cannot multiply the score.
- The assisted comparison adds human knowledge. It does not show that TESLA can independently derive those expected values. The fixtures cover standard HTML and ARIA controls. Closed components, cross-origin resources, remote services, long-running operations and custom widgets remain outside these measurements.
- Real-app human decisions live in browser storage and are keyed by execution or campaign. The in-memory campaign can expire at server restart or eviction. Export before leaving. JSON and Markdown reference evidence but do not embed media. Review exported URLs and text before sharing.
- Use a disposable environment. SCOUT's read-only discovery blocks non-read requests, but applications can implement side effects on reads. Never supply sensitive data or approve a workflow that could affect production.
