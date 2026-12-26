"""Public workflow contracts for downstream scoring only. Identical for both variants."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Contract:
    title: str
    kind: str
    control: str
    expect: str = ""
    stage: str = "assertion generation"
    why: str = ""


MATRIX = {
    "store": [
        Contract(
            "Bag subtotal for one item",
            "observe",
            "Add stoneware mug",
            "Subtotal $24.00",
            why="The quantity changes even when the price is wrong. The unit price must be asserted.",
        ),
        Contract(
            "Hide sold-out stock",
            "toggle",
            "In stock only",
            "Stoneware mug / Tea bowl",
            why="Checked state alone says nothing about inventory membership.",
        ),
        Contract(
            "Ascending price order",
            "observe",
            "Price low first",
            "Saucer / Tea bowl / Stoneware mug",
            why="Both sorts reorder the cards. An ordering rule is needed.",
        ),
        Contract("Second catalogue page has content", "navigate", "Next collection"),
        Contract(
            "Activate voucher",
            "observe",
            "Apply welcome discount",
            "10% applied",
            "classification",
            "Unchanged UI is weak evidence. Confirmation requires the discount result.",
        ),
        Contract(
            "Unknown query has empty state",
            "empty_search",
            "Find pottery",
            "No pieces found",
            why="The no-results query has no inferred result copy.",
        ),
        Contract(
            "Double activation saves once",
            "repeat",
            "Keep for later",
            "1 saved piece",
            why="A repeat proposal needs a cardinality requirement.",
        ),
        Contract(
            "Recommendations finish",
            "loading",
            "",
            "",
            "classification",
            "A progress timeout is heuristic evidence. There is no contractual finish deadline.",
        ),
        Contract(
            "Catalogue fits a phone",
            "baseline",
            "",
            "",
            "classification",
            "Measured overflow is a layout warning. The engine has no intent for scrolling containers.",
        ),
        Contract(
            "Quantity rejects zero",
            "range_min",
            "Units",
            "",
            "discovery",
            "The defective field omits its minimum. The planner only probes declared bounds.",
        ),
    ],
    "tasks": [
        Contract(
            "Created task survives refresh",
            "submit",
            "Create task",
            "Task created",
            why="Success and durable title require an explicit persistence contract.",
        ),
        Contract(
            "One weekly review per double activation",
            "repeat",
            "Add weekly review",
            "1 review entries",
            why="A double activation requires an idempotency requirement.",
        ),
        Contract(
            "Completion checkbox changes state", "toggle", "Complete Draft budget"
        ),
        Contract(
            "Rename the first task",
            "submit",
            "Update title",
            "First: Test River",
            why="The address of the updated row is a business rule.",
        ),
        Contract(
            "Archive completed items",
            "observe",
            "Archive finished",
            "2 remaining",
            why="The status updates in either case. The expected remaining count is missing.",
        ),
        Contract(
            "Professional task filter",
            "filter_reset",
            "Show",
            "2 tasks shown",
            why="The option is selected even when the list stays unchanged.",
        ),
        Contract(
            "Recover sync after retry",
            "recovery",
            "Retry sync",
            "Up to date",
            why="The planner needs a recovery indicator after reconnecting.",
        ),
        Contract("Show insights disclosure", "expand", "Insights"),
        Contract(
            "Task title is required",
            "required",
            "Task title",
            "",
            "discovery",
            "Omitting required removes the generated blank-input probe. The rule must come from requirements.",
        ),
        Contract("Personal tab becomes selected", "tab", "Assigned to me"),
    ],
    "console": [
        Contract(
            "Pacific seat count",
            "filter_reset",
            "Region",
            "6 seats",
            why="Native selection changes without the expected seat aggregation.",
        ),
        Contract(
            "Annual cost from monthly price",
            "observe",
            "Annual estimate",
            "Annual $1008",
            why="A changed figure is not evidence of correct arithmetic.",
        ),
        Contract(
            "Digest setting retained",
            "toggle",
            "Weekly digest",
            "@checked",
            why="The initial checkbox toggle succeeds. Persistence needs a second observation.",
        ),
        Contract(
            "Display newly saved team",
            "submit",
            "Save team",
            "Team: Test River",
            why="The post-save display is an application-specific requirement.",
        ),
        Contract(
            "Reject malformed contact on submission",
            "invalid",
            "Billing address",
            "",
            "assertion generation",
            "Native invalidity is detected, but the handler overrides validation. The generated probe stops before submitting.",
        ),
        Contract("Mobile menu opens", "mobile_menu", "Team menu"),
        Contract(
            "Retry restores analytics",
            "recovery",
            "Retry analytics",
            "Analytics ready",
            why="Recovery requires an explicit success state.",
        ),
        Contract("Dismiss shortcuts with Escape", "dialog", "Shortcuts"),
        Contract(
            "Earlier activity shows previous week",
            "navigate",
            "Older activity",
            "Last week",
            why="Both pages have the right URL and nonempty text. The time range needs an oracle.",
        ),
        Contract(
            "Unknown member empty state",
            "empty_search",
            "Member search",
            "No team members found",
            why="The result count needs a no-match expectation.",
        ),
    ],
}


def match(rule: Contract, plans: list[dict]) -> dict | None:
    for case in plans:
        if case["kind"] != rule.kind or (
            case["kind"] == "toggle" and case["profile"] != "normal"
        ):
            continue
        if not rule.control or any(
            s.get("target") == rule.control for s in case["steps"]
        ):
            return case
    return None
