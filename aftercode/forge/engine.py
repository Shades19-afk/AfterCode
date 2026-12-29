"""One reviewed ATLAS inference objective. Model output is never executable input."""

import asyncio
import json
from time import monotonic
from uuid import uuid4

from ..atlas.contracts import Inference
from ..atlas.provider import HTTPProvider, Provider, slot
from ..intelligence.boundary import sha
from ..models.provider import Adapter, approved
from ..scout.models import now
from .context import RISKS, Context, check_live, prepare
from .integrity import Refusal, validate
from .library import save, store_candidate
from .models import Attempt, Generate, Generation, Proposal, Replacement


class LocalWriter(HTTPProvider):
    schema = Replacement.model_json_schema()


def rationale(category: str, symbol: str, edit: Replacement) -> str:
    """Describe the edit without retaining candidate code or model narrative."""
    if (
        category == "calculation"
        and "+" in edit.before
        and "*" in edit.after
        and "*" not in edit.before
    ):
        effect = "The replacement introduces multiplication where the original used addition. This could account for a quantity that should scale with a rate."
    elif "await " in edit.after and "await " not in edit.before:
        effect = "The replacement adds a wait for an asynchronous result before subsequent work can use it."
    else:
        effect = {
            "calculation": "The selected expression may compute the wrong quantity or use the wrong units.",
            "filter": "The inclusion rule controls which records survive the filter.",
            "ordering": "Changing how keys are compared can change the order without changing the records.",
            "async": "The timing of asynchronous results can affect which value reaches the caller.",
            "props": "Changing the supplied component inputs can correct the value rendered by the child.",
            "persistence": "Changing the stored representation or key could restore the intended value on reload.",
            "loading": "The pending flag determines when the progress indicator is visible.",
            "transformation": "The conversion step determines how the input is represented downstream.",
            "event": "The handler controls which action runs and when it runs.",
            "validation": "Changing the acceptance rule can distinguish invalid inputs at the reported boundary.",
            "layout": "The selected style controls how content fits inside its container.",
            "response": "The mapping determines which response field reaches the application.",
            "recovery": "Changing handling of exceptional inputs can preserve normal behavior while covering the failure case.",
            "binding": "The binding determines which state value the user sees.",
        }[category]
    return f"Review the {category} change in {symbol}. {effect}"


def strict_pairs(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate key")
    return obj


async def request(
    config: Inference, prompt: str, a: Attempt, provider: Provider | None
) -> Replacement:
    progress = {"calls": 0, "chunks": 0}
    start = monotonic()
    try:
        async with asyncio.timeout(config.timeout):
            client = provider or LocalWriter(config)
            try:
                raw = await client.generate(config, prompt, progress)
            finally:
                if not provider:
                    await client.close()
    except Exception as exc:
        a.provider_failures = 1
        raise Refusal("Local provider unavailable or generation incomplete.") from exc
    finally:
        a.latency_ms = round((monotonic() - start) * 1000)
        a.calls = progress["calls"]
        a.input_tokens = progress.get("input_tokens")
        a.output_tokens = progress.get("output_tokens")
    try:
        edit = Replacement.model_validate(
            json.loads(raw, object_pairs_hook=strict_pairs)
        )
        edit.model_dump_json()
    except (ValueError, RecursionError) as exc:
        raise Refusal("Invalid replacement schema.") from exc
    a.structured = True
    return edit


async def candidate(
    ctx: Context,
    job: Generate,
    seen: set[str],
    provider: Provider | None,
    progress: dict,
) -> Proposal:
    q = ctx.objective
    plan = ctx.plan
    target = plan.target
    if not target:
        raise Refusal("No approved target.")
    config = (
        approved(provider.profile)
        if isinstance(provider, Adapter)
        else Inference(
            model="qwen3.5:4b",
            share=True,
            context=q.window,
            output=q.output,
            timeout=60,
        )
    )
    p = Proposal(
        model=config.model,
        id=uuid4().hex,
        at=now(),
        project=q.project,
        run=q.run,
        investigation=q.investigation,
        category=q.category,
        target=target,
        evidence=plan.evidence,
        observed=q.observed,
        expected=q.expected,
        regression=q.regression,
        context=q.context,
        shared=plan.shared,
        window=q.window,
        output=q.output,
        explanation="No replacement retained.",
        risk=RISKS[q.category],
        uncertainty="The cause and behavioral effect remain unverified. No tests were run.",
        state="Rejected",
        stages=[],
        attempts=[],
        regenerations=0,
    )
    for n in range(job.retries + 1):
        suffix = " Consider a different minimal implementation." if seen else ""
        if n:
            suffix += " Retry. " + p.attempts[-1].reason
        progress.update(stage="Checking live evidence", attempt=n + 1)
        await asyncio.to_thread(check_live, ctx)
        progress.update(stage="Generating locally with " + config.model)
        a = Attempt()
        p.attempts.append(a)
        p.regenerations = n
        try:
            edit = await request(config, ctx.prompt + suffix, a, provider)
            progress.update(stage="Checking patch integrity")
            if "Generated" not in p.stages:
                p.stages.append("Generated")
            data = ctx.files[target.path]
            updated, end = validate(data, target, edit, a)
            if sha(updated) in seen:
                raise Refusal("Duplicate alternative.")
        except Refusal as exc:
            a.reason = str(exc)
            if a.provider_failures:
                break
            continue
        p.proposed_end = end
        p.stages.append("Structurally valid")
        p.explanation = rationale(q.category, target.symbol, edit)
        p.state = "Awaiting verification" if plan.tests else "Verification unavailable"
        if not plan.tests:
            p.reason = "No associated existing test located. The proposed regression check still needs implementation."
        progress.update(stage="Preparing isolated copy")
        try:
            p.stages.append(p.state)
            await asyncio.to_thread(store_candidate, ctx, p, edit, updated)
        except (OSError, ValueError, ImportError) as exc:
            p.stages.pop()
            p.state = "Rejected"
            p.handoff = None
            a.reason = (
                str(exc)
                if isinstance(exc, Refusal)
                else "Could not safely prepare the isolated copy."
            )
            break
        seen.add(sha(updated))
        return p
    p.stages.append("Rejected")
    p.reason = p.attempts[-1].reason
    await asyncio.to_thread(save, p, "")
    return p


async def generate(
    job: Generate, provider: Provider | None = None, status: dict | None = None
) -> Generation:
    progress = status if status is not None else {}
    progress.update(stage="Reviewing revisions")
    ctx = await asyncio.to_thread(prepare, job.objective)
    if ctx.plan.approval != job.approval:
        raise Refusal("The reviewed plan changed. Review again.")
    result = Generation(candidates=[])
    seen: set[str] = set()
    progress.update(stage="Waiting for the ATLAS inference slot")
    async with slot():
        for i in range(job.alternatives):
            progress.update(candidate=i + 1)
            p = await candidate(ctx, job, seen, provider, progress)
            result.candidates.append(p)
            if p.attempts[-1].provider_failures:
                break
    return result
