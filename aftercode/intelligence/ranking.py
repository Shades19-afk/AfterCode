"""Optional ranking experiments. The original retrieval path stays intact."""

from collections import defaultdict

from ..watson.models import Observation
from .catalog import excerpt, load
from .contracts import SourceOptions
from .search import Index, Search


def rerank(lex: list[dict], hybrid: list[dict], mode: str, limit: int) -> list[dict]:
    if mode in {"hybrid", "validated"}:
        return hybrid[:limit]
    if mode == "lexical":
        return lex[:limit]

    def signals(h):
        return set(h["reasons"]) - {
            "lexical BM25",
            "recent file history",
            "working tree change",
        }

    structural = [h for h in hybrid if signals(h)]
    if mode == "structural":
        return structural[:limit]
    if mode == "exact":
        return [h for h in structural if "exact symbol" in signals(h)][:limit]
    if mode == "fusion":
        scores: dict[str, float] = defaultdict(float)
        items = {}
        for ranking in [lex, structural]:
            for i, h in enumerate(ranking, 1):
                scores[h["id"]] += 1 / (60 + i)
                items[h["id"]] = h
        return [
            {
                **items[k],
                "score": v,
                "reasons": [*items[k]["reasons"], "reciprocal rank fusion"],
            }
            for k, v in sorted(scores.items(), key=lambda pair: -pair[1])[:limit]
        ]
    if mode == "functions":
        return sorted(lex, key=lambda h: not h["symbol"])[:limit]
    if mode == "diverse":
        seen: set[str] = set()
        front: list[dict] = []
        rest: list[dict] = []
        for h in lex:
            (rest if h["path"] in seen else front).append(h)
            seen.add(h["path"])
        return (front + rest)[:limit]
    if mode != "adaptive":
        raise ValueError("Unknown ranking")
    # A frame may only be the caller. Promote a unique explicit symbol,
    # retaining lexical neighbors when an address and symptom disagree.
    exact = [h for h in structural if "exact symbol" in signals(h)]
    result = lex or structural
    if len(exact) == 1:
        result = [exact[0], *[h for h in lex if h["id"] != exact[0]["id"]]]
    if len(result) > 1 and result[0]["score"] > 3 * result[1]["score"]:
        limit = min(3, limit)
    return result[:limit]


def rankings(
    project: int,
    records: list[Observation],
    options: SourceOptions,
    keys: dict,
    modes: list[str],
) -> dict[str, list[dict]]:
    files, state = load(project)
    if (
        not state
        or project != options.project
        or any(r.project != project for r in records)
    ):
        raise ValueError("No authorized index")
    index = Index(files, state)
    pools: dict[str, dict[str, dict]] = {mode: {} for mode in modes}
    for r in records[:12]:
        if r.result != "failure" or r.reliability == "incomplete":
            continue
        q = Search(
            query=(options.query + " " + r.code + " " + r.stage).strip(), top_k=12
        )
        args = (keys.get(r.id), r.location, r.path, r.component)
        lex = index.rank(q.model_copy(update={"strategy": "lexical"}), *args)
        hybrid = index.rank(q, *args) if modes != ["lexical"] else []
        for mode in modes:
            for n, h in enumerate(rerank(lex, hybrid, mode, options.top_k)):
                current = pools[mode].get(h["id"])
                if current is None or n < current["position"]:
                    pools[mode][h["id"]] = {**h, "evidence": r.id, "position": n}
    result = {}
    texts: dict[str, str] = {}
    for mode, pool in pools.items():
        ordered = sorted(pool.values(), key=lambda h: h["position"])[: options.top_k]
        for h in ordered:
            if h["id"] not in texts:
                texts[h["id"]] = excerpt(project, h)
            h["text"] = texts[h["id"]]
        result[mode] = ordered
    return result
