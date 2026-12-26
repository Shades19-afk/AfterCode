"""Nexus comparisons over observations. No browser access or data persistence."""

from collections import Counter
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

Source = Literal["contract", "approved", "declared", "inferred"]
Verdict = Literal["pass", "fail", "review", "skip", "invalid"]


@dataclass(frozen=True)
class Result:
    check: str
    source: Source
    status: Verdict
    reason: str
    expected: Any = None
    actual: Any = None

    def export(self) -> dict[str, Any]:
        return asdict(self)


def number(value: Any) -> Decimal:
    if isinstance(value, bool):
        raise TypeError
    n = Decimal(str(value))
    # Bounded precision keeps products and totals exact for ordinary UI values.
    if not n.is_finite() or n.as_tuple().exponent not in range(-6, 7) or abs(n) > 10**6:
        raise ValueError
    return n


def records(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise TypeError
    for row in value:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("id"), str)
            or not row["id"]
        ):
            raise ValueError
    return value


def ids(rows: list[dict[str, Any]]) -> list[str]:
    return sorted(row["id"] for row in rows)


def differences(expected: Counter[str], rows: list[dict[str, Any]]) -> str:
    seen = Counter(ids(rows))
    return f"{(expected - seen).total()} missing, {(seen - expected).total()} extra"


def match(check: str, data: dict[str, Any], source: Source) -> Result:
    """Call after a scenario has supplied observations and its prerequisites."""

    def outcome(ok: bool, reason: str, expected: Any, actual: Any) -> Result:
        status: Verdict = (
            "review" if source == "inferred" else ("pass" if ok else "fail")
        )
        return Result(
            check,
            source,
            status,
            reason + (" (matches)" if ok else " (mismatch)"),
            expected,
            actual,
        )

    def skip(reason: str) -> Result:
        return Result(check, source, "skip", reason)

    if source not in ("contract", "approved", "declared", "inferred"):
        raise ValueError("Unknown expectation source")
    if not isinstance(data, dict):
        return Result(check, source, "invalid", "Observation must be an object")
    try:
        if check == "subtotal":
            if data.get("formula") != "quantity*unit_price":
                return skip(
                    "Specify a simple subtotal excluding fees, discounts and tax"
                )
            expected = number(data["quantity"]) * number(data["unit_price"])
            actual = number(data["subtotal"])
            tol = number(data.get("tolerance", 0))
            if tol < 0:
                raise ValueError
            return outcome(
                abs(expected - actual) <= tol,
                f"Subtotal with tolerance {tol}",
                str(expected),
                str(actual),
            )
        if check == "count_delta":
            values = [data[k] for k in ("before", "delta", "after")]
            if any(type(x) is not int for x in values) or min(values[0], values[2]) < 0:
                raise ValueError
            expected_count = values[0] + values[1]
            return outcome(
                expected_count == values[2],
                "Count after action",
                expected_count,
                values[2],
            )
        if check in {
            "sort",
            "filter",
            "reset",
            "create",
            "delete",
            "persist",
            "update",
            "api_ui",
        }:
            if data.get("complete") is not True:
                return skip(
                    "Require complete comparable snapshots from a stable dataset"
                )
            before, after = records(data["before"]), records(data["after"])
            if len(ids(before)) != len(set(ids(before))):
                return skip("Ambiguous starting identifiers")
            if check == "sort":
                if len(before) < 2:
                    return skip("Need at least two records")
                key, kind, direction = data["field"], data["kind"], data["direction"]
                if kind not in ("number", "text") or direction not in ("asc", "desc"):
                    raise ValueError

                def by_id(rows: list[dict[str, Any]]) -> dict[str, Any]:
                    result = {}
                    for row in rows:
                        v = row[key]
                        if kind == "text" and not isinstance(v, str):
                            raise ValueError
                        result[row["id"]] = number(v) if kind == "number" else v
                    return result

                initial = by_id(before)
                if ids(before) != ids(after) or initial != by_id(after):
                    return outcome(
                        False,
                        "Sort changed membership or values",
                        "unchanged set and values",
                        differences(Counter(ids(before)), after)
                        if ids(before) != ids(after)
                        else "changed field values",
                    )
                target = sorted(initial.values(), reverse=direction == "desc")
                actual_order = [initial[row["id"]] for row in after]
                return outcome(
                    target == actual_order,
                    "Ordered field values",
                    direction,
                    "ordered" if target == actual_order else "out of order",
                )
            if check == "filter":
                if not before:
                    return skip("Empty starting dataset")
                field, needle = data["field"], data["value"]

                def selected(row: dict[str, Any]) -> bool:
                    return type(row[field]) is type(needle) and row[field] == needle

                wanted = ids([r for r in before if selected(r)])
                valid = wanted == ids(after) and all(selected(r) for r in after)
                return outcome(
                    valid,
                    "Exact filter membership and displayed field",
                    f"{len(wanted)} matching records",
                    differences(Counter(wanted), after)
                    + f", {sum(not selected(r) for r in after)} wrong values",
                )
            if check in {"reset", "create", "delete"}:
                target_ids = Counter(ids(before))
                if check != "reset":
                    item = data["id"]
                    if not isinstance(item, str) or not item:
                        raise ValueError
                    if (item in target_ids) != (check == "delete"):
                        return skip("Record precondition unmet")
                    target_ids[item] += 1 if check == "create" else -1
                return outcome(
                    target_ids == Counter(ids(after)),
                    "Record membership including duplicates",
                    f"{target_ids.total()} records with specified IDs",
                    differences(target_ids, after),
                )
            if check == "api_ui":
                if not before:
                    return skip("No API rows to compare")
                field = data["field"]

                def project(rows: list[dict[str, Any]]) -> dict[str, Any]:
                    return {r["id"]: (type(r[field]), r[field]) for r in rows}

                ok = ids(before) == ids(after) and project(before) == project(after)
                return outcome(
                    ok,
                    "API/UI membership and field equality",
                    "same",
                    "same" if ok else "different",
                )
            item, field = data["id"], data["field"]
            prior = [r[field] for r in before if r["id"] == item]
            current = [r[field] for r in after if r["id"] == item]
            if len(prior) != 1:
                return skip("Target missing before operation")
            if check == "persist" and data.get("reloaded") is not True:
                return skip("Confirm a reload before persistence comparison")
            required = prior[0] if check == "persist" else data["expected"]
            ok = (
                len(current) == 1
                and type(current[0]) is type(required)
                and current[0] == required
            )
            return outcome(
                ok,
                "Target field comparison",
                "one matching row",
                "matched" if ok else "absent, duplicated or changed",
            )
        if check == "eventually":
            deadline = number(data["timeout_ms"])
            if deadline <= 0:
                raise ValueError
            # Relative samples from the start of the operation.
            last = Decimal(-1)
            first = None
            for sample in data["samples"]:
                elapsed = number(sample["ms"])
                if (
                    elapsed < 0
                    or elapsed <= last
                    or type(sample["reached"]) is not bool
                ):
                    raise ValueError
                last = elapsed
                if sample["reached"] and first is None:
                    first = elapsed
            if first is not None and first <= deadline:
                return outcome(
                    True, "Condition observed in time", str(deadline), str(first)
                )
            if last < deadline or data.get("observed_through_deadline") is not True:
                return skip("Incomplete observation window")
            return outcome(
                False,
                "Condition missed its deadline",
                str(deadline),
                str(first) if first is not None else "unobserved",
            )
        return skip("Unsupported expectation")
    except KeyError:
        return skip("Missing required evidence or contract field")
    except (TypeError, ValueError, InvalidOperation, OverflowError):
        return Result(
            check, source, "invalid", "Check observation types, units and ranges"
        )
