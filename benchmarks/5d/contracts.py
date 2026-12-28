"""Human-authored action plans, kept separate from the key and the discovery pipeline."""


def click(name):
    return {"action": "click", "target": name}


def text(value):
    return {"action": "assert_text", "value": value, "timeout_ms": 1000}


def rule(check, target, **options):
    return {"check": check, "target": target, **options}


PLANS = [
    {
        1: ([click("Reserve chair")], rule("count_delta", "count")),
        2: (
            [click("Move to noon"), text("Visit saved"), {"action": "refresh"}],
            rule("persist", "visits", record="D14", baseline=2),
        ),
        3: ([click("View in UTC"), text("Thursday")], None),
    },
    {
        1: (
            [click("Calculate mileage")],
            rule("subtotal", "total", quantity="distance", unit_price="rate"),
        ),
        2: ([click("Lowest first")], rule("sort", "claims")),
        3: ([click("Check claim"), text("Amount must be positive")], None),
    },
    {
        1: ([click("East only")], rule("filter", "bins", value="East")),
        2: ([click("Move BX")], rule("update", "bins", record="BX", value="North")),
        3: (
            [
                click("Mark empty"),
                {
                    "action": "assert_state",
                    "target": "Dispatch",
                    "value": "disabled",
                    "timeout_ms": 1000,
                },
            ],
            None,
        ),
        8: (
            [click("Load stock"), text("Stock loaded")],
            rule("api_ui", "stock", endpoint="/stock", field="amount"),
        ),
    },
    {
        1: ([click("Queue brief")], rule("create", "queue", record="F9")),
        2: (
            [click("Extract text")],
            rule("eventually", "ocr", value="Text ready", deadline_ms=600),
        ),
        3: ([click("Preview brief"), text("Preview")], None),
    },
]
