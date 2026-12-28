"""Correlate observations, then check each proposed claim against its anchors."""

from itertools import combinations

from .guidance import GUIDES
from .models import Cause, Claim, Edge, Hypothesis, Observation, Ranking

RULES: dict[str, dict[str, Cause]] = {
    "Orbit": {
        "runtime.version": "runtime",
        "deps.conflict": "dependencies",
        "deps.missing": "dependencies",
        "python.dependency": "dependencies",
        "config.environment": "configuration",
        "build.script": "configuration",
        "deploy.configuration": "configuration",
        "typescript.compile": "compilation",
        "module.missing": "compilation",
        "import.invalid": "compilation",
        "python.import": "compilation",
    },
    "Atlas": {
        "Dependency lock": "dependencies",
        "Build script": "configuration",
        "Test script": "configuration",
        "Manifest unreadable": "configuration",
    },
    "SCOUT": {
        "network": "request",
        "requests": "request",
        "exceptions": "exception",
        "exception": "exception",
        "overflow": "layout",
    },
    "Nexus": {
        "subtotal": "calculation",
        "persist": "persistence",
        "api_ui": "binding",
        "update": "binding",
        "filter": "binding",
        "reset": "binding",
        "sort": "ordering",
    },
    "PIXEL": {k: "layout" for k in ("width", "overlap", "clip", "overlay", "edge")},
    "BOLT": {
        "duplicate": "duplicate",
        **{
            k: "latency"
            for k in (
                "api",
                "task",
                "script",
                "paint",
                "navigation",
                "blocking",
                "server",
                "budget-load",
                "budget-lcp",
                "budget-ttfb",
                "budget-longest",
            )
        },
    },
}


def family(o: Observation) -> Cause | None:
    if (
        o.result != "failure"
        or o.reliability == "incomplete"
        or o.role in {"termination", "insufficient", "warning"}
    ):
        return None
    cause = RULES.get(o.module, {}).get(o.code)
    if cause == "latency" and (o.value is None or o.value <= 0 or not o.metric):
        return None
    return cause


def relationship(a: Observation, b: Observation) -> Edge | None:
    if (
        a.profile
        and b.profile
        and a.profile != b.profile
        or "missing" in (a.result, b.result)
    ):
        return None
    if a.workflow and b.workflow and a.workflow != b.workflow:
        return None
    if a.path and b.path and a.path != b.path:
        return None
    if a.component and b.component and a.component != b.component:
        return None

    def edge(kind, why):
        return Edge(left=a.id, right=b.id, relation=kind, reason=why)

    path = a.path and a.path == b.path
    component = a.component and a.component == b.component
    flow = a.workflow and a.workflow == b.workflow
    source = a.location.startswith("source ") and a.location == b.location
    if "pass" in (a.result, b.result):
        if (
            {a.result, b.result} == {"pass", "failure"}
            and a.code == b.code
            and a.module == b.module
            and (component or path or flow)
        ):
            return edge("contradiction", "Same check recorded conflicting outcomes")
        return None
    if flow and {a.code, b.code} == {"before_refresh", "persist"}:
        return edge("sequence", "Text observed before the failed reload check")
    if a.result == "context" or b.result == "context":
        if (
            a.metric
            and a.metric == b.metric
            and a.module == b.module == "BOLT"
            and "measurement" in (a.code, b.code)
            and a.code != b.code
        ):
            return edge("context", "Same laboratory metric")
        return None
    if (a.signature and a.signature == b.signature) or (
        a.fingerprint
        and a.fingerprint == b.fingerprint
        and a.location == b.location
        and a.code == b.code
    ):
        return edge("repeat", "Matching error signature or repeated observation")
    if (
        a.module == b.module == "SCOUT"
        and a.phase == b.phase
        and bool(a.signature) != bool(b.signature)
        and family(a) == family(b)
        and family(a) in {"request", "exception"}
    ):
        return edge("context", "Event and aggregate for the same browser check")
    if source:
        return edge("dependency", "Same recorded source line")
    if path:
        return edge("dependency", "Same request path")
    if component:
        return edge("dependency", "Same component")
    if (
        a.stage
        and a.stage == b.stage
        and a.stage != "Unknown"
        and "termination" in {a.role, b.role}
    ):
        return edge("symptom", "Exit reported in the same pipeline stage")
    if (
        flow
        and {a.module, b.module} == {"SCOUT", "Nexus"}
        and (
            a.code in {"assert_text", "assert_visible"}
            or b.code in {"assert_text", "assert_visible"}
        )
    ):
        return edge("context", "Same workflow, outcome checks may overlap")
    if (
        {a.code, b.code} == {"overflow", "width"}
        and a.profile
        and a.profile == b.profile
    ):
        return edge("symptom", "Same viewport overflow checks")
    if {a.code, b.code} == {"Dependency lock", "deps.conflict"}:
        return edge("dependency", "Install constraints and lock configuration")
    return None


def graph(records: list[Observation]) -> list[Edge]:
    edges = []
    for a, b in combinations(records, 2):
        if a.clock == b.clock == "observed" and b.at < a.at:
            a, b = b, a
        e = relationship(a, b)
        if e:
            if a.clock == b.clock == "observed" and a.at < b.at:
                e.reason += " · earlier observation first"
            edges.append(e)
    return sorted(edges, key=lambda e: e.relation != "contradiction")[:240]


def linked(key: str, edges: list[Edge], types: set[str]) -> list[str]:
    return [
        e.right if key == e.left else e.left
        for e in edges
        if key in (e.left, e.right) and e.relation in types
    ]


def candidates(records: list[Observation], edges: list[Edge]) -> Ranking:
    ranked: list[tuple[int, Claim]] = []
    for r in records:
        cause = family(r)
        if not cause:
            continue
        score = (
            3
            + int(r.reliability == "confirmed")
            + 2 * int(r.role == "primary")
            + int(bool(r.path or r.signature))
        )
        if r.module == "Atlas" or r.role == "secondary":
            score -= 2
        if linked(r.id, edges, {"contradiction"}):
            score -= 4
        if r.occurrences > 1:
            score += 1
        if cause == "persistence" and (seq := linked(r.id, edges, {"sequence"})):
            ranked.append(
                (score + 1, Claim(cause="acknowledgement", support=[r.id, seq[0]]))
            )
        ranked.append((score, Claim(cause=cause, support=[r.id])))
    choices: dict[str, Claim] = {}
    for _, claim in sorted(ranked, key=lambda p: -p[0]):
        choices.setdefault(claim.cause, claim)
    return Ranking(hypotheses=list(choices.values())[:3])


def validate(
    claim: Claim,
    records: list[Observation],
    run: str,
    project: int | None,
    *,
    model: bool = False,
) -> Hypothesis | None:
    """Independently reconstruct evidence requirements. Never trust a proposed edge or confidence."""
    by_id = {r.id: r for r in records}
    if (
        len(by_id) != len(records)
        or len(set(claim.support)) != len(claim.support)
        or any(k not in by_id for k in claim.support)
    ):
        return None
    if any(o.run != run or o.project != project for o in records):
        return None
    cause = claim.cause
    required = "persistence" if cause == "acknowledgement" else cause
    citations = [by_id[k] for k in claim.support]
    anchor = next((r for r in citations if family(r) == required), None)
    if not anchor:
        return None
    matches = {
        r.id: e.relation
        for r in records
        if r != anchor and (e := relationship(anchor, r))
    }
    if cause == "acknowledgement" and not any(
        matches.get(k) == "sequence" for k in claim.support
    ):
        return None
    for r in citations:
        if r == anchor:
            continue
        if matches.get(r.id) not in {
            "repeat",
            "sequence",
            "dependency",
            "symptom",
            "context",
        }:
            return None
        if family(r) != required and not (
            matches[r.id] == "sequence"
            or (
                r.code == "measurement"
                and r.metric == anchor.metric
                and r.value is not None
            )
        ):
            return None
    opposing = [k for k, v in matches.items() if v == "contradiction"]
    corroborated = any(
        family(by_id[k]) == required
        and by_id[k].module != anchor.module
        and by_id[k].result == "failure"
        for k in matches
    )
    guide = GUIDES[cause]
    support = list(claim.support)
    if corroborated:
        support.extend(
            k
            for k in matches
            if k not in support
            and family(by_id[k]) == required
            and by_id[k].module != anchor.module
        )
    return Hypothesis(
        cause=cause,
        support=support[:5],
        explanation=guide.explanation,
        beginner=guide.beginner,
        component=guide.component,
        location=anchor.location,
        contradictions=opposing,
        missing=["Independent reproduction isolating this cause"]
        + (["Reconcile the conflicting outcomes"] if opposing else []),
        alternatives=[guide.alternative],
        confidence="Insufficient evidence"
        if opposing
        else "Strongly supported"
        if corroborated and cause != "acknowledgement"
        else "Plausible",
        verification=[
            guide.check,
            "Repeat the approved check on a corrected fixture and a healthy control.",
        ],
        inspect=guide.inspect,
        remediation=guide.remediation,
        side_effects=guide.risk,
        limitations="A matching signal does not establish causality. "
        + (
            "A warning may reflect intended behavior."
            if anchor.reliability == "warning"
            else "The observation applies only to this run."
        ),
        origin="model reviewed" if model else "deterministic",
    )
