import asyncio
from time import monotonic

from ..atlas.contracts import Inference
from ..atlas.provider import Provider
from ..watson.models import Hypothesis, Observation, Usage
from .catalog import excerpt, load
from .contracts import Citation, Context, SourceOptions
from .reason import check, citation, propose
from .search import Index, Search


def retrieve(
    project: int,
    records: list[Observation],
    options: SourceOptions,
    keys: dict[str, list[str]],
    lexical=False,
) -> list[dict]:
    files, state = load(project)
    if not state or options.project != project:
        raise ValueError("No authorized index")
    index = Index(files, state)
    hits: dict[str, dict] = {}
    for r in records[:12]:
        if r.project != project:
            raise ValueError("Scope mismatch")
        if r.result != "failure" or r.reliability == "incomplete":
            continue
        search = Search(
            query=(options.query + " " + r.code + " " + r.stage).strip(),
            top_k=options.top_k,
            strategy="lexical" if lexical else "hybrid",
        )
        for hit in index.rank(search, keys.get(r.id), r.location, r.path, r.component):
            previous = hits.get(hit["id"])
            if not previous or previous["score"] < hit["score"]:
                hits[hit["id"]] = {**hit, "evidence": r.id}
    result = []
    for hit in sorted(hits.values(), key=lambda h: -h["score"])[: options.top_k]:
        result.append({**hit, "text": excerpt(project, hit)})
    return result


def resolve_citation(project: int, ref: Citation, files: dict) -> dict:
    if project != ref.project or ref.path not in files:
        raise ValueError("Unavailable citation")
    file = files[ref.path]
    chunk = next((x for x in file["chunks"] if x["id"] == ref.id), None)
    if (
        not chunk
        or file["revision"] != ref.revision
        or (chunk["symbol"], chunk["start"], chunk["end"])
        != (ref.symbol, ref.start, ref.end)
    ):
        raise ValueError("Invalid citation")
    return {**chunk, "path": ref.path, "revision": ref.revision}


def verify(project: int, refs: list[Citation]) -> None:
    files, _ = load(project)
    for ref in refs:
        excerpt(project, resolve_citation(project, ref, files))


def protected(local: list[Hypothesis]) -> bool:
    return bool(
        local
        and (
            local[0].confidence
            in {"Strongly supported", "Verified by an explicit independent check"}
            or local[0].cause in {"runtime", "dependencies", "calculation", "ordering"}
            and not local[0].contradictions
        )
    )


async def augment(
    options: SourceOptions,
    project: int | None,
    records: list[Observation],
    keys: dict,
    local: list[Hypothesis],
    config: Inference | None,
    usage: Usage,
    provider: Provider | None = None,
) -> Context:
    ctx = Context()
    if options.project != project or not project:
        raise ValueError("Choose the audited registered project")
    start = monotonic()
    try:
        hits = await asyncio.to_thread(retrieve, project, records, options, keys)
    except (OSError, ValueError, ImportError):
        ctx.decision = "Index unavailable or stale. Refresh the local index."
        return ctx
    ctx.search_ms = round(1000 * (monotonic() - start), 2)
    ctx.matches = [citation(project, h) for h in hits]
    if not hits:
        ctx.decision = "No matching source evidence."
    elif protected(local):
        ctx.decision = "Specific deterministic lead retained. Inference skipped."
    elif not config or not options.share or config.timeout < 1:
        ctx.decision = "Local source matches only."
    elif any(h.contradictions for h in local):
        ctx.decision = (
            "Resolve contradictory evidence before attributing a source cause."
        )
    elif config.kind == "compatible" and not options.external:
        raise ValueError("External source sharing not authorized")
    else:
        try:
            picks, selected = await propose(
                records,
                options.query,
                hits,
                config,
                usage,
                provider,
                lambda: verify(project, ctx.matches),
            )
            await asyncio.to_thread(verify, project, ctx.matches)
            ctx.leads = check(picks, records, selected, project, usage)
            ctx.decision = (
                "Checked source hypotheses for review."
                if ctx.leads
                else "Model abstained or no source claim survived validation."
            )
            if local and picks.leads and local[0].cause != picks.leads[0].cause:
                ctx.disagreements.append(
                    f"Local lead {local[0].cause} · model proposed {picks.leads[0].cause}. Local ranking retained."
                )
        except Exception:  # noqa: BLE001 - do not expose project or provider diagnostics
            usage.fallback = "Source context unavailable, invalid, stale or over budget"
            ctx.decision = usage.fallback
    return ctx
