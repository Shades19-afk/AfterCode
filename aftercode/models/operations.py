"""Task routing, selected WATSON evidence comparison and ephemeral local vectors."""

import asyncio
import math
from contextlib import asynccontextmanager

from pydantic import Field

from ..atlas.contracts import Inference, InvestigationRequest
from ..atlas.provider import SLOT, Unavailable, slot
from ..audit import store
from ..bolt.models import digest
from ..intelligence.routes import prepare
from ..intelligence.search import Search
from ..scout.models import Strict
from ..watson.inference import prepare as evidence_prompt
from ..watson.models import Investigation, Ranking
from ..watson.reasoning import validate
from .config import LOCK, Profile, Task, handle, load
from .ledger import Attempt
from .provider import Adapter, Transport, approved, count, options, resolve


def bind(c: Inference | None, task: Task) -> Adapter | None:
    if not c:
        return None
    with LOCK:
        client = resolve(c, task)
    p = client.profile
    c.context = p.context
    c.output = p.output
    c.model_mib = p.model_mib
    c.timeout = p.timeout
    c.retries = 0
    if not client.legacy:
        c.stream = False
    c.cache = False
    return client


def investigator(spec: InvestigationRequest) -> Adapter | None:
    adapter = bind(spec.inference, "code" if spec.source else "watson")
    if adapter and spec.strategy != "legacy":
        # Local strategies return Picks even when there are no source excerpts.
        adapter.contract = "code"
    if adapter and spec.second_opinion and adapter.profile.retries:
        raise Unavailable("Disable retries before approving a second review.")
    return adapter


def attribute(result: Investigation, provider: Adapter | None):
    if provider:
        result.usage.provider = provider.profile.provider
        result.usage.model = provider.profile.model
        result.usage.cached = provider.cached
        if provider.error:
            result.usage.fallback = provider.error


class Compare(Strict):
    audit: str = Field(pattern="^[a-f0-9]{32}$")
    investigation: str = Field(pattern="^[a-f0-9]{32}$")
    profiles: list[str] = Field(min_length=2, max_length=4)
    review: str
    approved: bool
    external: bool = False
    multiple: bool = False


def sources() -> list[dict]:
    with store.database() as db:
        import json

        records = []
        for row in db.execute(
            "SELECT report FROM centre_runs WHERE status IN ('complete','partial') ORDER BY rowid DESC LIMIT 40"
        ):
            audit = json.loads(row[0])
            for inv in audit.get("investigations", []):
                if inv.get("run") == audit["id"] and any(
                    r.get("result") == "failure" for r in inv.get("records", [])
                ):
                    records.append(
                        {
                            "audit": audit["id"],
                            "investigation": inv["id"],
                            "at": inv["at"],
                            "count": len(inv["records"]),
                        }
                    )
        return records


def signature(profiles: list[Profile]) -> str:
    return digest([handle(p, "watson") for p in profiles])


EXTRA: set[object] = set()


@asynccontextmanager
async def lane():
    # Ordinary ATLAS workers keep the original shared semaphore. Comparisons can
    # borrow only the additional lanes explicitly configured by the user.
    marker = object()
    while True:
        if SLOT.acquire(blocking=False):
            break
        with LOCK:
            if len(EXTRA) < load().concurrency - 1:
                EXTRA.add(marker)
                break
        await asyncio.sleep(0.05)
    try:
        yield
    finally:
        with LOCK:
            if marker in EXTRA:
                EXTRA.remove(marker)
            else:
                SLOT.release()


async def evaluate(inv: Investigation, adapter: Adapter) -> dict:
    p = adapter.profile
    c = approved(p)
    row: dict = {
        "provider": p.provider,
        "model": p.model,
        "valid": False,
        "structured": False,
        "supported": 0,
        "claims": 0,
        "error": "",
        "accuracy": None,
    }
    try:
        text, ids = evidence_prompt(inv.records, inv.links, None, c, 3)
        async with lane():
            raw = await adapter.generate(c, text, {})
        ranking = Ranking.model_validate_json(raw)
        row.update(structured=True, claims=len(ranking.hypotheses))
        distinct = set()
        for claim in ranking.hypotheses:
            claim.support = [ids.get(k, "unknown") for k in claim.support]
            h = validate(claim, inv.records, inv.run, inv.project, model=True)
            if h and not h.contradictions and claim.cause not in distinct:
                distinct.add(claim.cause)
        row.update(
            supported=len(distinct), valid=len(distinct) == len(ranking.hypotheses)
        )
    except Unavailable as exc:
        row["error"] = str(exc)
    except (ValueError, TypeError, LookupError):
        row["error"] = "Response failed evidence validation."
    attempts = adapter.attempts

    def total(field: str):
        values = [getattr(a, field) for a in attempts]
        return sum(values) if values and None not in values else None

    row.update(
        input=total("input"),
        output=total("output"),
        estimate=total("estimate"),
        latency_ms=total("latency"),
        cached=adapter.cached,
        attempts=len(attempts),
    )
    return row


async def compare(req: Compare) -> list[dict]:
    settings = load()
    catalog = {p.id: p for p in settings.profiles if p.capability == "chat"}
    if (
        len(set(req.profiles)) != len(req.profiles)
        or not set(req.profiles) <= catalog.keys()
        or req.review != signature(settings.profiles)
    ):
        raise Unavailable("Model selection changed or invalid. Refresh settings.")
    chosen = [catalog[key] for key in req.profiles]
    external = sum(p.external for p in chosen)
    if (
        not req.approved
        or external
        and (settings.local_only or not req.external)
        or external > 1
        and not req.multiple
    ):
        raise Unavailable(
            "Review sharing and separately approve multiple external requests."
        )
    audit = store.read(req.audit, set())
    inv = next(
        (
            Investigation.model_validate(x)
            for x in audit.get("investigations", [])
            if x["id"] == req.investigation
        ),
        None,
    )
    if (
        audit["status"] not in {"complete", "partial"}
        or not inv
        or inv.run != req.audit
        or inv.project != audit["project"]
        or not any(r.result == "failure" for r in inv.records)
        or any(r.run != req.audit or r.project != inv.project for r in inv.records)
    ):
        raise Unavailable("Choose a completed investigation with matching evidence.")
    with LOCK:
        if req.review != signature(settings.profiles):
            raise Unavailable("Connection changed. Review again.")
        adapters = [Adapter(p, "watson") for p in chosen]
    return await asyncio.gather(*(evaluate(inv, adapter) for adapter in adapters))


async def rerank(project: int, s: Search) -> dict:
    if not s.share_embeddings or not s.query or s.strategy != "hybrid":
        raise ValueError
    p = load().choose("embeddings")
    if not p or handle(p, "embeddings") != s.embedding:
        raise Unavailable("Select a current local embedding profile.")
    index, hits, items, stale = await asyncio.to_thread(prepare, project, s)
    label = "no candidates"
    if items:
        label = "unavailable · structural fallback"
        async with slot():
            a = Attempt(p, "embeddings")
            state = "failed"
            try:
                async with asyncio.timeout(p.timeout):
                    client = Transport("ollama")
                    try:
                        await client.local_check(p)
                        data = await client.fetch(
                            "/embed",
                            {
                                "model": p.model,
                                "input": [
                                    s.query[:320],
                                    *[x["text"][:420] for x in items],
                                ],
                                "truncate": False,
                                "options": options(p),
                            },
                        )
                        first, *vectors = data["embeddings"]
                        a.input = count(data.get("prompt_eval_count"))
                        similarities = {}
                        for item, v in zip(items, vectors, strict=True):
                            score = sum(
                                x * y for x, y in zip(first, v, strict=True)
                            ) / (math.hypot(*first) * math.hypot(*v))
                            if not math.isfinite(score):
                                raise ValueError
                            similarities[item["id"]] = score
                        hits = index.rank(s, semantic=similarities)
                        state = "ok"
                        label = "local reranking"
                    finally:
                        await client.close()
            except asyncio.CancelledError:
                state = "cancelled"
                raise
            except (
                Unavailable,
                ValueError,
                ArithmeticError,
                TypeError,
                LookupError,
                TimeoutError,
            ):
                state = "Embedding unavailable"
            finally:
                a.finish(state)
    focus = s.focus or (hits[0]["id"] if hits else "")
    if focus and focus not in index.nodes:
        raise ValueError
    return {
        "hits": hits,
        "total": len(index.nodes),
        "stale": stale,
        "semantic": label,
        "graph": index.graph(focus, s.depth) if focus else None,
    }
