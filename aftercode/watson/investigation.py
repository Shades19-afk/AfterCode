"""Orchestration for explicitly selected local investigation policies."""

import asyncio
from time import monotonic

from ..atlas.contracts import InvestigationRequest
from ..atlas.provider import Provider
from ..intelligence.catalog import excerpt
from ..intelligence.contracts import Context, Lead, Pick, Picks
from ..intelligence.ranking import rankings
from ..intelligence.reason import CHECKS, citation, compact, propose
from ..intelligence.service import verify
from .attribution import review, route
from .models import Decision, Hypothesis, Observation, Usage


def legacy_review(
    run: str,
    project: int | None,
    records: list[Observation],
    local: list[Hypothesis],
    context: Context | None,
    query: str,
) -> Decision:
    """Annotate new legacy results without replacing their original ordering or evidence."""
    picks = Picks(leads=[])
    hits = []
    reasons = [
        "Original WATSON ranking retained separately. Review is limited to returned claims."
    ]
    if context and project and context.leads:
        try:
            refs = [lead.citation for lead in context.leads]
            verify(project, refs)
            for lead in context.leads:
                ref = lead.citation
                hit = ref.model_dump()
                position = next(
                    i for i, c in enumerate(context.matches) if c.id == ref.id
                )
                hits.append(
                    {
                        **hit,
                        "position": position,
                        "text": compact(excerpt(project, hit)),
                    }
                )
                alias = next(
                    i for i, r in enumerate(records, 1) if r.id == ref.evidence
                )
                picks.leads.append(
                    Pick(cause=lead.cause, evidence=alias, source=len(hits))
                )
        except (ValueError, OSError, ImportError, StopIteration):
            picks = Picks(leads=[])
            hits = []
            reasons.append(
                "Source attribution unavailable or stale. Refresh before reuse."
            )
    result = review("legacy", records, local, picks, hits, query, reasons)
    result.handoff.run = run
    result.handoff.project = project
    return result


async def investigate_local(
    options: InvestigationRequest,
    run: str,
    project: int | None,
    records: list[Observation],
    local: list[Hypothesis],
    keys: dict,
    usage: Usage,
    provider: Provider | None,
) -> tuple[Decision, Context | None]:
    start = monotonic()
    config = options.inference
    source = options.source
    strategy = options.strategy
    hits: list[dict] = []
    ctx = None
    query = ""
    if source:
        if not project or project != source.project:
            raise ValueError("Choose the registered audit project")
        ctx = Context()
        query = source.query
        mode = "lexical" if strategy == "deterministic" else strategy
        try:
            results = await asyncio.to_thread(
                rankings, project, records, source, keys, [mode]
            )
            hits = results[mode]
            ctx.matches = [citation(project, h) for h in hits]
            ctx.decision = (
                "Local source matches for review." if hits else "No matching source."
            )
        except (ValueError, ImportError, OSError):
            ctx.decision = "Index unavailable or stale. Refresh the local index."
        ctx.search_ms = round(1000 * (monotonic() - start), 2)
    budget = config.timeout if config else 0
    allowed, reasons = route(strategy, records, local, hits, budget, bool(source))
    empty = Picks(leads=[])
    decision = review(strategy, records, local, empty, [], query, reasons)
    decision.handoff.run = run
    decision.handoff.project = project
    if not allowed or not config:
        return decision, ctx
    if config.kind != "ollama" or not config.share or (source and not source.share):
        raise ValueError("Local sharing approval required")

    def recheck():
        if project and ctx:
            verify(project, ctx.matches)

    async def consult(items: list[dict], counter: Usage):
        remaining = budget - (monotonic() - start)
        if remaining < 1:
            raise TimeoutError
        cap = config.model_copy(update={"timeout": int(remaining)})
        picks, subset = await propose(
            records, query, items, cap, counter, provider, recheck
        )
        await asyncio.to_thread(recheck)
        return picks, subset

    try:
        picks, subset = await consult(hits, usage)
        decision = review(strategy, records, local, picks, subset, query, reasons)
        # Blind second read is optional. It cannot promote an unsupported claim.
        if (
            options.second_opinion
            and len(subset) > 1
            and picks.leads
            and (len(picks.leads) > 1 or not decision.ranking)
            and budget - (monotonic() - start) >= 2
        ):
            extra = Usage()
            try:
                other, reverse = await consult(list(reversed(subset)), extra)
                second = review(strategy, records, local, other, reverse, query, [])
                decision.routing.append(
                    "Blind second reading with reversed excerpts. Agreement adds no independent support."
                )
                for item in second.claims:
                    if item.category != "source":
                        continue
                    item.retained = False
                    item.reason = "Blind alternative only. " + item.reason
                    decision.claims.append(item)
                    if item.support != "Supported inference":
                        continue
                    for i in list(decision.ranking):
                        first = decision.claims[i]
                        if (
                            first.category == "source"
                            and first.evidence == item.evidence
                            and (
                                first.cause != item.cause or first.source != item.source
                            )
                        ):
                            first.retained = False
                            first.confidence = "Investigative hypothesis"
                            first.reason = "Competing attribution in blind review. Isolate the observation."
                            decision.ranking.remove(i)
                            decision.handoff.withheld.append(
                                "Competing source attribution."
                            )
                if decision.handoff.candidate not in [
                    decision.claims[i].cause for i in decision.ranking
                ]:
                    decision.handoff.candidate = None
                    decision.handoff.evidence = []
                    decision.handoff.ranges = []
                    decision.confidence = "Insufficient information"
                    decision.handoff.verification = "Trace the competing source locations with the same failing input."
            except Exception:  # noqa: BLE001 - optional review failure cannot supply evidence
                decision.routing.append(
                    "Blind review unavailable. No second opinion recorded."
                )
            finally:
                for attr in ("calls", "latency_ms", "input_tokens", "output_tokens"):
                    if getattr(extra, attr) is not None:
                        setattr(
                            usage,
                            attr,
                            (getattr(usage, attr) or 0) + getattr(extra, attr),
                        )
        await asyncio.to_thread(recheck)
        usage.rejected = sum(
            c.category in {"source", "proposal"} and not c.retained
            for c in decision.claims
        )
        if ctx:
            if picks.leads and local and picks.leads[0].cause != local[0].cause:
                ctx.disagreements.append(
                    f"Local lead {local[0].cause} · model proposed {picks.leads[0].cause}. See claim review."
                )
            for i in decision.ranking:
                claim = decision.claims[i]
                if claim.source and claim.cause:
                    ctx.leads.append(
                        Lead(
                            cause=claim.cause,
                            explanation=CHECKS[claim.cause][1],
                            check=claim.verify,
                            citation=claim.source,
                        )
                    )
            ctx.decision = (
                "Checked source hypotheses for review."
                if ctx.leads
                else "No source claim passed individual review."
            )
    except Exception:  # noqa: BLE001 - never persist provider or file diagnostics
        usage.fallback = "Inference unavailable, stale or over budget."
        decision = review(
            strategy, records, local, empty, [], query, [*reasons, usage.fallback]
        )
        if ctx:
            ctx.leads = []
            ctx.decision = usage.fallback
    return decision, ctx
