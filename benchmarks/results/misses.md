# Missed confirmations by workflow

Only confirmed verdicts count as detections. A verified probe can miss a broken business outcome. The probe column omits the initial page load.

## Automatic

| Workflow | Verdict | Probe | Limitation | Extra rule needed | Why missed |
|---|---|---|---|---|---|
| store 3 · Ascending price order | verified | click → assert_page | assertion generation | Yes | Both sorts reorder the cards. An ordering rule is needed. |
| store 5 · Activate voucher | suspicious | click → assert_page | classification | Yes | Unchanged UI is weak evidence. Confirmation requires the discount result. |
| store 8 · Recommendations finish | suspicious | assert_page | classification | Deadline or layout policy | A progress timeout is heuristic evidence. There is no contractual finish deadline. |
| store 9 · Catalogue fits a phone | suspicious | Mobile viewport and document width | classification | Deadline or layout policy | Measured overflow is a layout warning. The engine has no intent for scrolling containers. |
| store 1 · Bag subtotal for one item | verified | click → assert_page | assertion generation | Yes | The quantity changes even when the price is wrong. The unit price must be asserted. |
| store 2 · Hide sold-out stock | verified | click → assert_state | assertion generation | Yes | Checked state alone says nothing about inventory membership. |
| store 6 · Unknown query has empty state | skipped | Draft withheld for review | assertion generation | Yes | The no-results query has no inferred result copy. |
| store 7 · Double activation saves once | skipped | Draft withheld for review | assertion generation | Yes | A repeat proposal needs a cardinality requirement. |
| store 10 · Quantity rejects zero | skipped | Survey only. No matching scenario | discovery | Yes | The defective field omits its minimum. The planner only probes declared bounds. |
| tasks 1 · Created task survives refresh | skipped | Draft withheld for review | assertion generation | Yes | Success and durable title require an explicit persistence contract. |
| tasks 5 · Archive completed items | verified | click → assert_page | assertion generation | Yes | The status updates in either case. The expected remaining count is missing. |
| tasks 6 · Professional task filter | verified | select → assert_state → select → assert_state | assertion generation | Yes | The option is selected even when the list stays unchanged. |
| tasks 7 · Recover sync after retry | skipped | Draft withheld for review | assertion generation | Yes | The planner needs a recovery indicator after reconnecting. |
| tasks 9 · Task title is required | skipped | Survey only. No matching scenario | discovery | Yes | Omitting required removes the generated blank-input probe. The rule must come from requirements. |
| tasks 2 · One weekly review per double activation | skipped | Draft withheld for review | assertion generation | Yes | A double activation requires an idempotency requirement. |
| tasks 4 · Rename the first task | skipped | Draft withheld for review | assertion generation | Yes | The address of the updated row is a business rule. |
| console 1 · Pacific seat count | verified | select → assert_state → select → assert_state | assertion generation | Yes | Native selection changes without the expected seat aggregation. |
| console 2 · Annual cost from monthly price | verified | click → assert_page | assertion generation | Yes | A changed figure is not evidence of correct arithmetic. |
| console 4 · Display newly saved team | skipped | Draft withheld for review | assertion generation | Yes | The post-save display is an application-specific requirement. |
| console 7 · Retry restores analytics | skipped | Draft withheld for review | assertion generation | Yes | Recovery requires an explicit success state. |
| console 9 · Earlier activity shows previous week | verified | click → assert_url → assert_page | assertion generation | Yes | Both pages have the right URL and nonempty text. The time range needs an oracle. |
| console 3 · Digest setting retained | verified | click → assert_state | assertion generation | Yes | The initial checkbox toggle succeeds. Persistence needs a second observation. |
| console 5 · Reject malformed contact on submission | verified | fill → assert_state | assertion generation | Yes | Native invalidity is detected, but the handler overrides validation. The generated probe stops before submitting. |
| console 10 · Unknown member empty state | skipped | Draft withheld for review | assertion generation | Yes | The result count needs a no-match expectation. |

## Assisted

| Workflow | Verdict | Probe | Limitation | Extra rule needed | Why missed |
|---|---|---|---|---|---|
| store 8 · Recommendations finish | suspicious | assert_page | classification | Deadline or layout policy | A progress timeout is heuristic evidence. There is no contractual finish deadline. |
| store 9 · Catalogue fits a phone | suspicious | Mobile viewport and document width | classification | Deadline or layout policy | Measured overflow is a layout warning. The engine has no intent for scrolling containers. |
| store 10 · Quantity rejects zero | skipped | Survey only. No matching scenario | discovery | Yes | The defective field omits its minimum. The planner only probes declared bounds. |
| tasks 9 · Task title is required | skipped | Survey only. No matching scenario | discovery | Yes | Omitting required removes the generated blank-input probe. The rule must come from requirements. |
| tasks 2 · One weekly review per double activation | verified | double → assert_text | execution | Already supplied | The first insertion moved the button. The coordinate double-click produced one activation. Separate locator clicks produce two entries. |
| console 5 · Reject malformed contact on submission | verified | fill → assert_state | assertion generation | Yes | Native invalidity is detected, but the handler overrides validation. The generated probe stops before submitting. |
