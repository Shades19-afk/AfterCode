"""Bounded review. The model never writes an observation, location or verdict."""

import re

from ..intelligence.contracts import Picks
from ..intelligence.reason import CHECKS, citation
from .models import Assessment, Decision, Handoff, Hypothesis, Observation
from .reasoning import family, graph, linked

# Require a symptom AND mechanism-specific behavior. A token, function name,
# keyword in a comment, or an async declaration alone is insufficient.
TESTS = {
    "async": (
        r"promise|pending|before|early|undefined|coroutine|wait|later|immediate",
        r"\b(?:const|let|var)?\s*\w+\s*=\s*(?!await\b)\w+\([^)]*\)[\s\S]{0,180}\breturn\s+\w+\.|\b(?:fetch|save|load)\w*\([^)]*\)[\s\S]{0,60}\breturn\b",
    ),
    "loading": (
        r"busy|load|spin|progress|pending",
        r"(?:busy|loading|pending|spinner)\w*\s*[=(]\s*(?:true|false)",
    ),
    "calculation": (
        r"total|amount|cost|price|rate|tax|percent|sum|units|expected|[0-9]",
        r"(?:\w|\))\s*[-+*/%]\s*[\w(]",
    ),
    "persistence": (
        r"reload|persist|reopen|save|restart|storage|refresh|restore",
        r"\b(?:write|save|setItem|getItem|persist|commit|rollback)\w*\s*\(",
    ),
    "filter": (
        r"missing|exclude|include|filter|hidden|visible|only|listed|inactive",
        r"\.filter\s*\(|\bfor\b.+\bif\b|\bwhere\(",
    ),
    "props": (
        r"render|display|prop|shows?|label|component|preview|selected",
        r"<[A-Z]\w*\s+[^>]*\w+\s*=\s*\{",
    ),
    "transformation": (
        r"convert|format|normalize|names?|field|mapped|prefix|case|instead",
        r"\.map\(|\bfor\b.+\bin\b|\.to\w+Case\(|\.split\(|\.join\(",
    ),
    "response": (
        r"response|payload|status|json|returned|api|server|empty",
        r"\.json\(|\.(?:status|ok)\b|\b(?:payload|response|data)\.\w+",
    ),
    "ordering": (
        r"order|sort|first|last|ascending|descending",
        r"\b(?:sort|sorted|reverse)\(",
    ),
    "binding": (
        r"state|stale|render|selected|previous|synchron|update",
        r"\b(?:set[A-Z]\w+|useState|useEffect|render)\s*\(",
    ),
    "request": (r"http|request|endpoint|network", r"\b(?:fetch|request|get|post)\("),
    "exception": (r"error|exception|throw|raise", r"\b(?:throw|raise)\s+\w+"),
    "compilation": (r"compile|module|import|type", r"\b(?:import|export)\s+"),
    "layout": (
        r"width|height|viewport|overflow|clip",
        r"\b(?:width|height|overflow)\s*:",
    ),
}
DIRECT = {"runtime", "dependencies", "calculation", "ordering"}
NEXT = "Capture expected and actual outcomes on a disposable control at the first divergence."


def direct(h: Hypothesis) -> bool:
    return not h.contradictions and (
        h.confidence
        in {"Strongly supported", "Verified by an explicit independent check"}
        or h.cause in DIRECT
    )


def route(
    strategy: str,
    records: list[Observation],
    local: list[Hypothesis],
    hits: list[dict],
    budget: float,
    source: bool,
) -> tuple[bool, list[str]]:
    conflicts = {
        i
        for e in graph(records)
        if e.relation == "contradiction"
        for i in (e.left, e.right)
    }
    usable = [
        r
        for r in records[:12]
        if r.result == "failure"
        and r.reliability == "confirmed"
        and r.id not in conflicts
    ]
    anchors = [
        h
        for h in local
        if direct(h)
        and all(
            any(r.id == k and r.reliability == "confirmed" for r in records)
            for k in h.support
        )
    ]
    covered = {k for h in anchors for k in h.support}
    pending = {r.id for r in usable} - covered
    located = any(
        "recorded line" in h["reasons"] or "exact symbol" in h["reasons"] for h in hits
    )
    reasons = [
        f"{len(usable)} confirmed failure(s) without conflicts, {len(conflicts)} conflicting records, {sum(r.result == 'missing' for r in records)} missing.",
        f"{len(anchors)} specific local lead(s), {sum(h.confidence == 'Strongly supported' for h in anchors)} corroborated across engines.",
        f"{len(hits)} matches. "
        + (
            "Direct source signal available." if located else "No direct source signal."
        ),
    ]
    if strategy == "deterministic" or budget < 2:
        return False, reasons + [
            "Local review only. Inference disabled or time budget exhausted."
        ]
    if not usable:
        return False, reasons + [
            "No uncontradicted confirmed failure. Collect a controlled observation."
        ]
    if strategy == "adaptive" and not pending:
        return False, reasons + [
            "Specific local evidence covers the failures. Preserve the local ranking."
        ]
    if source and not any(
        h["evidence"] in (pending if strategy == "adaptive" else {r.id for r in usable})
        and h["score"] > 0
        for h in hits
    ):
        return False, reasons + [
            "No relevant source match for the unresolved failures."
        ]
    return True, reasons + [
        "Review unresolved failures using "
        + ("scoped excerpts." if source else "observations only.")
    ]


def label(r: Observation) -> str:
    return f"{r.module} · {r.code} · {r.result} · {r.reliability}"


def review(
    strategy: str,
    records: list[Observation],
    local: list[Hypothesis],
    picks: Picks,
    selected: list[dict],
    query: str,
    routing: list[str],
) -> Decision:
    by_id = {r.id: r for r in records}
    run = records[0].run if records else ""
    project = records[0].project if records else None
    if len(by_id) != len(records) or any(
        r.project != project or r.run != run for r in records
    ):
        raise ValueError("Mixed evidence scope")
    edges = graph(records)
    claims: list[Assessment] = []
    confirmed = []
    for observed in records:
        r = observed
        if r.result not in {"failure", "pass"} or r.reliability not in {
            "confirmed",
            "observed",
        }:
            continue
        confirmed.append(r.id)
        claims.append(
            Assessment(
                category="observation",
                evidence=[r.id],
                observation=label(r),
                contradictions=linked(r.id, edges, {"contradiction"}),
                support="Directly observed",
                confidence="Confirmed observation",
                reason="Recorded outcome only.",
                verify="Compare the same operation under the same conditions.",
            )
        )
    for h in local:
        rows = [by_id[k] for k in h.support]
        strong = direct(h) and all(r.reliability == "confirmed" for r in rows)
        valid = not h.contradictions and all(r.reliability == "confirmed" for r in rows)
        claims.append(
            Assessment(
                category="rule",
                cause=h.cause,
                evidence=h.support,
                observation=", ".join(label(r) for r in rows),
                contradictions=h.contradictions,
                missing=h.missing,
                alternatives=h.alternatives,
                support="Contradicted"
                if h.contradictions
                else "Deterministically established"
                if strong
                else "Plausible hypothesis",
                confidence="Strongly supported diagnosis"
                if strong
                else "Investigative hypothesis"
                if valid
                else "Insufficient information",
                reason="Conflicting outcome."
                if h.contradictions
                else "Specific detector or cross-engine agreement establishes the condition only."
                if strong
                else "Generic rule mapping needs an independent discriminator.",
                verify=h.verification[0],
                retained=valid
                and (strong or strategy == "deterministic" or strategy == "legacy"),
            )
        )
    for pos, hit_row in enumerate(selected):
        hit_row.setdefault("position", pos)
    for p in picks.leads:
        record = (
            records[p.evidence - 1] if p.evidence <= min(12, len(records)) else None
        )
        hit = selected[p.source - 1] if 0 < p.source <= len(selected) else None
        opposing = linked(record.id, edges, {"contradiction"}) if record else []
        item = Assessment(
            category="source" if selected else "proposal",
            cause=p.cause,
            evidence=[record.id] if record else [],
            observation=label(record) if record else "No matching observation",
            contradictions=opposing,
            missing=["Independent reproduction isolating this mechanism"],
            support="Unsupported",
            confidence="Insufficient information",
            reason="Unknown evidence alias.",
            verify=CHECKS[p.cause][2] if p.cause in CHECKS else NEXT,
        )
        claims.append(item)
        if not record:
            continue
        r = record
        if opposing:
            item.support = "Contradicted"
            item.reason = "Matching pass and failure."
            item.verify = "Reconcile conflicting runs under identical inputs."
        elif r.result != "failure" or r.reliability != "confirmed":
            item.reason = "No confirmed failure."
        elif p.source == 0 and not selected and family(r) == p.cause:
            item.support = "Plausible hypothesis"
            item.confidence = "Investigative hypothesis"
            item.retained = strategy == "ai"
            item.reason = (
                "Consistent with the detector. No independent source attribution."
            )
        elif not hit or hit["evidence"] != r.id or not project:
            item.reason = "Missing or mismatched source alias."
            item.missing.append("A source range linked to this observation")
        else:
            item.source = citation(project, hit)
            patterns = TESTS.get(p.cause)
            code = re.sub(
                r"/\*.*?\*/|//[^\n]*|#[^\n]*|\"[^\"\n]*\"|'[^'\n]*'|"
                + chr(96)
                + r"[^"
                + chr(96)
                + r"]*"
                + chr(96),
                " ",
                hit["text"],
                flags=re.DOTALL,
            )
            if (
                not patterns
                or p.cause not in CHECKS
                or not re.search(CHECKS[p.cause][0], code, re.IGNORECASE)
                or not re.search(
                    patterns[1],
                    code,
                    re.IGNORECASE if p.cause not in {"props", "binding"} else 0,
                )
            ):
                item.reason = (
                    "Location exists but the excerpt lacks the proposed behavior."
                )
                item.missing.append("Mechanism-specific source behavior")
            elif not (
                family(r) == p.cause
                or re.search(patterns[0], r.condition + " " + query, re.IGNORECASE)
            ):
                item.reason = "Behavior present but the symptom does not distinguish this mechanism."
                item.support = "Plausible hypothesis"
                item.confidence = "Investigative hypothesis"
                item.missing.append("Discriminating symptom or direct detector")
            elif not hit["symbol"] or not (
                family(r) == p.cause
                or {"exact symbol", "recorded line", "route"} & set(hit["reasons"])
                or hit["score"] > 0
                and hit.get("position", 0) == 0
            ):
                item.reason = "No specific link to the reported operation."
                item.missing.append("Unambiguous symbol or matching trace")
            else:
                item.support = "Supported inference"
                item.confidence = "Likely diagnosis"
                item.reason = "Confirmed failure, compatible symptom and matching source behavior. Execution remains unverified."
                item.retained = True
    # Compare evidence, never count votes. Ties for the same failure require a discriminator.
    for c in claims:
        if not c.cause:
            continue
        rivals = [
            x
            for x in claims
            if x.cause
            and x.cause != c.cause
            and set(c.evidence) & set(x.evidence)
            and x.support not in {"Unsupported", "Contradicted"}
        ]
        c.alternatives = list(
            dict.fromkeys([*c.alternatives, *(str(x.cause) for x in rivals)])
        )
        if (
            c.category == "source"
            and c.support == "Supported inference"
            and any(
                x.support in {"Deterministically established", "Supported inference"}
                for x in rivals
            )
        ):
            c.retained = False
            c.confidence = "Investigative hypothesis"
            c.missing.append("Observation distinguishing the competing explanations")
            c.reason = "Competing supported explanation. Keep the source proposal for review only."
    priority = {
        "Strongly supported diagnosis": 0,
        "Likely diagnosis": 1,
        "Investigative hypothesis": 2,
    }
    ranking = []
    seen = set()
    for i in sorted(
        range(len(claims)), key=lambda i: priority.get(claims[i].confidence, 3)
    ):
        if claims[i].retained and claims[i].cause not in seen:
            ranking.append(i)
            seen.add(claims[i].cause)
    primary = claims[ranking[0]] if ranking else None
    conflicts = sorted({k for c in claims for k in c.contradictions})
    ranges = [
        c.source
        for c in claims
        if primary and c.source and c.retained and c.cause == primary.cause
    ]
    withheld = [
        "Independent causal verification is absent. Automatic repair is disabled."
    ]
    if not primary:
        withheld.append("No supported candidate.")
    if (
        len(ranges) != 1
        or len(
            {
                c.source.id
                for c in claims
                if c.source and primary and c.cause == primary.cause
            }
        )
        > 1
    ):
        withheld.append("Missing or ambiguous source location.")
    if conflicts:
        withheld.append("Unresolved contradictory evidence.")
    if len(seen) > 1:
        withheld.append("Multiple causes need isolation.")
    step = (
        primary.verify
        if primary
        else "Reconcile the contradictory outcomes under identical inputs."
        if conflicts
        else next((c.verify for c in claims if c.cause), NEXT)
    )
    return Decision(
        strategy=strategy,
        routing=routing,
        claims=claims,
        ranking=ranking[:3],
        confidence=primary.confidence if primary else "Insufficient information",
        handoff=Handoff(
            run=run,
            project=project,
            confirmed=confirmed,
            candidate=primary.cause if primary else None,
            evidence=primary.evidence if primary else [],
            ranges=ranges,
            contradictions=conflicts,
            verification=step,
            withheld=withheld,
        ),
    )
