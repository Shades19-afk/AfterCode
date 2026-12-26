import unittest

from aftercode.nexus_core import match

A = {"id": "a", "cost": 10, "group": "hot"}
B = {"id": "b", "cost": 5, "group": "cold"}
C = {"id": "c", "cost": 5, "group": "cold"}
BASE = {"complete": True, "before": [A, B], "after": [A, B]}


class Comparisons(unittest.TestCase):
    def verify(self, check, good, bad):
        self.assertEqual(match(check, good, "approved").status, "pass")
        self.assertEqual(match(check, bad, "contract").status, "fail")
        self.assertEqual(match(check, bad, "inferred").status, "review")
        self.assertEqual(match(check, {}, "declared").status, "skip")

    def test_subtotal(self):
        d = {
            "formula": "quantity*unit_price",
            "quantity": 3,
            "unit_price": "0.10",
            "subtotal": "0.3",
        }
        self.verify("subtotal", d, dict(d, subtotal=0.31))
        self.assertEqual(
            match(
                "subtotal", dict(d, subtotal="0.31", tolerance=".01"), "approved"
            ).status,
            "pass",
        )
        for v in ["NaN", "$1.25", False, None, "Infinity"]:
            self.assertEqual(
                match("subtotal", dict(d, quantity=v), "approved").status, "invalid"
            )

    def test_count(self):
        self.verify(
            "count_delta",
            {"before": 0, "delta": 1, "after": 1},
            {"before": 0, "delta": 1, "after": 2},
        )

    def test_filter(self):
        d = dict(BASE, field="group", value="hot")
        self.verify("filter", dict(d, after=[A]), dict(d, after=[B]))
        self.verify("filter", dict(d, value="absent", after=[]), dict(d, after=[A, A]))

    def test_sort(self):
        d = dict(BASE, field="cost", kind="number", direction="asc")
        self.verify("sort", dict(d, after=[B, A]), d)
        self.verify(
            "sort", dict(d, before=[A, B, C], after=[C, B, A]), dict(d, after=[B, B])
        )
        self.verify(
            "sort", dict(d, direction="desc"), dict(d, after=[B, dict(A, cost=100)])
        )
        self.verify(
            "sort",
            dict(d, kind="text", field="id"),
            dict(d, kind="text", field="id", after=[B, A]),
        )

    def test_crud(self):
        d = dict(BASE, id="c")
        self.verify("create", dict(d, after=[A, B, C]), dict(d, after=[A, B, B]))
        self.verify("delete", dict(BASE, id="a", after=[B]), dict(BASE, id="a"))
        self.verify("reset", dict(BASE, after=[B, A]), dict(BASE, after=[A, A]))
        d = dict(BASE, id="a", field="cost", expected=40)
        self.verify("update", dict(d, after=[dict(A, cost=40), B]), d)

    def test_persistence(self):
        d = dict(BASE, id="b", field="cost", reloaded=True)
        self.verify("persist", d, dict(d, after=[A]))
        self.assertEqual(
            match("persist", dict(d, reloaded=False), "contract").status, "skip"
        )

    def test_api_ui(self):
        d = dict(BASE, field="cost")
        self.verify("api_ui", d, dict(d, after=[A, dict(B, cost=20)]))
        self.assertEqual(
            match("api_ui", dict(d, complete=False), "approved").status, "skip"
        )

    def test_timing(self):
        d = {"timeout_ms": 200, "observed_through_deadline": True}
        self.verify(
            "eventually",
            dict(d, samples=[{"ms": 200, "reached": True}]),
            dict(d, samples=[{"ms": 200, "reached": False}]),
        )
        self.assertEqual(
            match("eventually", dict(d, samples=[]), "contract").status, "skip"
        )
