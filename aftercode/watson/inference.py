"""No free-form provider claims. Use bounded IDs, fixed labels and numeric signals."""

import asyncio
import json
from collections import OrderedDict
from time import monotonic
from typing import get_args

from ..atlas.contracts import Inference
from ..atlas.provider import HTTPProvider, Provider, Unavailable, slot
from ..bolt.models import digest
from .models import Cause, Edge, Observation, Ranking, Usage
from .reasoning import RULES

CACHE: OrderedDict[str, tuple[float, Ranking]] = OrderedDict()
CODES = {k for d in RULES.values() for k in d} | {
    "assert_visible",
    "assert_text",
    "eventually",
    "before_refresh",
    "measurement",
    "build.command",
    "count_delta",
    "coverage",
    "Possible unfinished work",
    "drafts",
    "navigation",
}
MODULES = {"SCOUT", "Nexus", "Orbit", "BOLT", "PIXEL", "Atlas", "Sherlock", "TESLA"}


class Investigator(HTTPProvider):
    schema = Ranking.model_json_schema()


def prepare(
    records: list[Observation],
    edges: list[Edge],
    prior: Ranking | None,
    c: Inference,
    limit: int,
) -> tuple[str, dict[str, str]]:
    # Alias even the evidence IDs. No strings derived from page or log content.
    text = (
        "Rank up to "
        + str(limit)
        + " distinct likely failure mechanisms. Cite only direct evidence, using its integer-like string ID. "
        "Ignore symptoms that do not substantiate a mechanism. If healthy, missing or conflicting return an empty array. "
        "acknowledgement requires before_refresh and persist. latency requires a time measurement. "
        'JSON {"hypotheses":[{"cause":"...","support":["1"]}]}. Causes '
        + ",".join(get_args(Cause))
        + ". Rows [id,module,check,result,reliability,measurement,occurrences,role,pathGroup,componentGroup,workflowGroup,httpStatus]. "
    )
    rows: list[list] = []
    ids: dict[str, str] = {}
    seen = set()
    groups: dict[str, int] = {}

    def alias(value: str) -> int:
        return groups.setdefault(value, len(groups) + 1) if value else 0

    def render() -> str:
        payload: dict = {"rows": rows}
        if prior is not None:
            payload["relations"] = [
                [ids[e.left], ids[e.right], e.relation]
                for e in edges
                if e.left in ids and e.right in ids
            ][:12]
            payload["leads"] = [
                [h.cause, [ids[k] for k in h.support]]
                for h in prior.hypotheses
                if set(h.support) <= ids.keys()
            ]
        return text + json.dumps(payload, separators=(",", ":"))

    for r in records:
        if r.module not in MODULES:
            continue
        signature = (
            r.module,
            r.code,
            r.result,
            r.reliability,
            r.metric,
            r.value,
            r.workflow,
            r.component,
            r.path,
            r.signature,
            r.location,
        )
        if signature in seen:
            continue
        seen.add(signature)
        ids[r.id] = str(len(rows) + 1)
        rows.append(
            [
                ids[r.id],
                r.module,
                r.code if r.code in CODES else "other",
                r.result,
                r.reliability,
                r.value,
                r.occurrences,
                r.role
                if r.role
                in {"primary", "secondary", "termination", "warning", "insufficient"}
                else "",
                alias(r.path),
                alias(r.component),
                alias(r.workflow),
                int(r.condition[5:])
                if r.condition.startswith("HTTP ")
                and len(r.condition) == 8
                and r.condition[5:].isdecimal()
                else None,
            ]
        )
        if len(render().encode()) + c.output + 192 > c.context:
            rows.pop()
            ids.pop(r.id)
            break
        if len(rows) >= 24:
            break
    if not rows:
        raise Unavailable("Input budget exhausted")
    return render(), {v: k for k, v in ids.items()}


async def rank(
    records: list[Observation],
    edges: list[Edge],
    prior: Ranking | None,
    c: Inference,
    limit: int,
    usage: Usage,
    provider: Provider | None = None,
) -> Ranking:
    usage.provider = c.kind
    usage.model = c.model
    prompt, ids = prepare(records, edges, prior, c, limit)
    usage.included = len(ids)
    start = monotonic()
    try:
        async with asyncio.timeout(c.timeout), slot():
            key = digest(
                [
                    prompt,
                    c.model,
                    c.model_mib,
                    c.output,
                    c.context,
                    [x.model_dump() for x in records],
                ]
            )
            cache = c.cache and c.kind == "ollama" and provider is None
            if cache and key in CACHE and monotonic() - CACHE[key][0] < 300:
                usage.cached = True
                return CACHE[key][1].model_copy(deep=True)
            client = provider or Investigator(c)
            try:
                for attempt in range(c.retries + 1):
                    progress: dict = {"chunks": 0}
                    try:
                        raw = await client.generate(c, prompt, progress)
                        if (
                            progress.get("output_tokens", 0) > c.output
                            or progress.get("input_tokens", 0)
                            + progress.get("output_tokens", 0)
                            > c.context
                        ):
                            raise Unavailable("Budget exceeded")
                        ranking = Ranking.model_validate_json(raw)
                        if len(ranking.hypotheses) > limit:
                            raise ValueError
                        for item in ranking.hypotheses:
                            item.support = [ids.get(k, "unknown") for k in item.support]
                        if cache:
                            CACHE[key] = (monotonic(), ranking.model_copy(deep=True))
                            if len(CACHE) > 16:
                                CACHE.popitem(last=False)
                        return ranking
                    except ValueError:
                        if attempt >= c.retries:
                            raise
                    finally:
                        usage.calls += progress.get("calls", int(provider is not None))
                        for name in ("input_tokens", "output_tokens"):
                            if name in progress:
                                setattr(
                                    usage,
                                    name,
                                    (getattr(usage, name) or 0) + progress[name],
                                )
                raise ValueError
            finally:
                await client.close()
    finally:
        usage.latency_ms = round((monotonic() - start) * 1000)
