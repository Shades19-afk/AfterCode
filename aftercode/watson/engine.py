import asyncio
import uuid
from time import monotonic

from ..atlas.contracts import InvestigationRequest
from ..atlas.provider import Provider
from ..intelligence.service import augment
from ..scout.models import now
from .evidence import normalize
from .inference import rank
from .investigation import investigate_local, legacy_review
from .models import Hypothesis, Investigation, Observation, Ranking, Usage
from .reasoning import candidates, family, graph, relationship, validate


def scope(
    records: list[Observation],
    options: InvestigationRequest,
    run: str,
    project: int | None,
) -> list[Observation]:
    if any(r.run != run or r.project != project for r in records) or len(
        {r.id for r in records}
    ) != len(records):
        raise ValueError("Mismatched evidence")
    selected = set(options.findings)
    focus = [r for r in records if r.id in selected and r.fingerprint]
    if len(focus) != len(selected):
        raise ValueError("Unknown finding")
    if focus:
        records = focus + [
            r
            for r in records
            if r.id not in selected and any(relationship(f, r) for f in focus)
        ]
    return sorted(
        records,
        key=lambda r: (
            r.id not in selected,
            r.result in {"context", "missing"},
            not family(r),
            r.reliability == "warning",
        ),
    )


def verified(
    proposed: Ranking,
    local: Ranking,
    records: list[Observation],
    run: str,
    project: int | None,
    usage: Usage,
    limit: int,
) -> list[Hypothesis]:
    results: dict[str, Hypothesis] = {}
    for model, ranking in [(True, proposed), (False, local)]:
        for item in ranking.hypotheses:
            h = validate(item, records, run, project, model=model)
            if not h or (model and (h.contradictions or item.cause in results)):
                usage.rejected += int(model)
                continue
            results.setdefault(item.cause, h)
        if model and proposed.hypotheses and not results:
            usage.fallback = "No supported model claims"
    return sorted(results.values(), key=lambda h: bool(h.contradictions))[:limit]


async def investigate(
    report: dict, options: InvestigationRequest, provider: Provider | None = None
) -> Investigation:
    start = monotonic()
    run, project = report["id"], report["project"]
    aliases: dict[str, str] = {}
    normalized = normalize(report, aliases)
    if options.findings:
        options = options.model_copy(
            update={"findings": [aliases.get(k, k) for k in options.findings]}
        )
    records = scope(normalized, options, run, project)
    gaps = list(
        dict.fromkeys(
            r.module + " · " + r.condition for r in records if r.result == "missing"
        )
    )[:12]
    if len(records) > 160:
        gaps.append(
            "Review remaining observations separately. Correlation limit reached."
        )
        records = records[:160]
    links = graph(records)
    local = candidates(records, links)
    limit = 1 if options.mode == "standard" else 3
    usage = Usage()
    proposed = Ranking(hypotheses=[])
    if (
        options.strategy == "legacy"
        and options.source is None
        and options.inference
        and options.inference.timeout < 1
    ):
        usage.fallback = "Insufficient audit time for inference"
    elif (
        options.strategy == "legacy"
        and options.source is None
        and options.inference
        and any(r.result == "failure" for r in records)
    ):
        try:
            proposed = await rank(
                records, links, local, options.inference, limit, usage, provider
            )
            if not proposed.hypotheses and local.hypotheses:
                usage.fallback = "Model abstained"
        except TimeoutError:
            usage.fallback = "Inference timeout"
        except Exception:  # noqa: BLE001 - suppress provider diagnostics
            usage.fallback = "Provider unavailable, invalid output or context exhausted"
    results = verified(proposed, local, records, run, project, usage, limit)
    source = None
    decision = None
    keys = {}
    if options.source:
        for i, area in enumerate(report["areas"]):
            for j, issue in enumerate(area["findings"]):
                pos = f"a{i}f{j}"
                keys[aliases.get(pos, pos)] = issue.get("search_keys", [])
            for j, event in enumerate(area.get("signals", [])):
                keys[f"a{i}s{j}"] = event.get("search_keys", [])
    if options.strategy != "legacy":
        decision, source = await investigate_local(
            options, run, project, records, results, keys, usage, provider
        )
    elif options.source:
        source = await augment(
            options.source,
            project,
            records,
            keys,
            results,
            options.inference,
            usage,
            provider,
        )
        source.leads = source.leads[:limit]
    primary = results[0] if results else None
    if decision:
        step = decision.handoff.verification
    elif primary and primary.contradictions:
        step = "Reconcile conflicting observations under identical conditions before proposing a correction."
    elif primary:
        step = primary.verification[0]
    elif gaps:
        step = "Complete the missing checks on an approved fixture before drawing conclusions."
    elif any(r.result == "failure" for r in records):
        step = "Capture the first failing operation and compare its expected and actual outcome on a healthy control."
    else:
        step = "No supported failure in this selection. Check coverage against the intended workflow."
    if decision is None:
        decision = await asyncio.to_thread(
            legacy_review,
            run,
            project,
            records,
            results,
            source,
            options.source.query if options.source else "",
        )
    connected = {
        k for e in links if e.relation != "contradiction" for k in (e.left, e.right)
    }
    return Investigation(
        decision=decision,
        source=source,
        id=uuid.uuid4().hex,
        run=run,
        project=project,
        at=now(),
        mode=options.mode,
        findings=options.findings,
        records=sorted(records, key=lambda r: r.at),
        links=links,
        unrelated=[
            r.id for r in records if r.result == "failure" and r.id not in connected
        ],
        hypotheses=results,
        confidence=primary.confidence if primary else "Insufficient evidence",
        next_step=step,
        gaps=gaps,
        usage=usage,
        duration_ms=round((monotonic() - start) * 1000),
    )
