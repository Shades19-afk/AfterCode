# WATSON investigations

WATSON explains saved Audit Centre observations. It can optionally read bounded source context from an authorized local index. It cannot run a workflow, issue tool commands or write a patch. The default audit and CLI never request inference. The [evaluation](INVESTIGATION_EVALUATION.md) found better first-choice accuracy with local rules on these synthetic cases.

## Try a disposable audit

Use the [manual setup](README.md#manual-setup) for a new checkout. With Python 3.12, the existing environment and built dashboard, run this from the root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m aftercode serve
```

1. Open http://127.0.0.1:8765 and select **Audit Centre → Mission Control → Use built-in sample**. Optionally enable Orbit and provide a disposable UTF-8 log containing the synthetic diagnostic `npm ERR! code ERESOLVE`.
2. Choose **WATSON after audit → Quick** and **Start audit**. The WATSON node waits for all test groups to finish. Its evidence includes incomplete coverage. Selecting **Off** leaves ordinary scheduling unchanged.
3. In the WATSON panel, select a lead, review its supporting records and follow links in the relationship graph or timeline. **Beginner** explains the symptom. **Engineer** shows recorded locations, group identifiers, measurements, assumptions and limitations. Screenshots and native reports are local links subject to engine retention.
4. For a manual investigation, open any finished audit in **Audit history**. Choose up to 40 findings or leave the selection empty for all. Choose a mode and press **Investigate**. Selected findings include directly related evidence. Reopening a report never repeats a test.
5. Use **Investigation history** and **Compare investigations** to compare saved results on this audit or the latest investigation on a compatible older audit. Different selections can produce different leads. Feedback is saved locally per investigation. Marking a diagnosis confirmed does not raise its confidence. Checklist ticks are temporary.

| Mode | Behavior |
| --- | --- |
| Quick | Local correlation and up to three checked leads. No provider. |
| Standard | One lead. Optionally request one model ranking with deterministic fallback. |
| Deep | Up to three ranked mechanisms with competing explanations, evidence checks and explicit conflicts. A single bounded model request can rank multiple causes. |

All modes check references and conflicts. Recommendations are suggestions for human review. A failed business expectation confirms an outcome mismatch. Its implementation cause remains a hypothesis. The pre-refresh text in a persistence check may have a different meaning than a save acknowledgement.

## Optional source context

Follow [Code Intelligence](CODE_INTELLIGENCE.md) to index an authorized registered project, then use that project in the audit. Enable **Retrieve evidence from this project's local index** for automatic or manual investigation. Source matches include the linked evidence ID, file, line interval, symbol and revision. A stale link requires refreshing the index and investigating again. A match is a lead for verification. The checked local diagnosis remains visible even if a model suggests a different explanation.

For source-aware reasoning you must also approve the symptom, source paths and excerpts for the selected model. A compatible endpoint needs separate source transmission approval. Without the source option, the original metadata-only workflow applies. [Milestone 6C evaluation](RETRIEVAL_EVALUATION.md) covers the new workflow separately.

## Optional inference

Install the optional transport and restart the server.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
```

Choose Standard or Deep, enable **Use AI for WATSON**, check the existing Ollama service at `127.0.0.1:11434`, choose an installed model and approve sharing for this request. The default model field suggests `qwen3.5:4b`. Nothing downloads weights. For automatic investigations, allow enough audit time for both testing and inference. A 90–120 second budget is a useful starting point for small fixtures.

The tested defaults are one shared inference slot, 4096 context tokens, 512 output tokens, a 4096 MiB installed weight ceiling, 45 seconds including queueing, temperature zero, streaming and zero retries. Enable one retry for malformed structured output if needed. The optional local five-minute cache holds 16 rankings keyed by the evidence and inference settings. Reuse still requires consent and validation. Model tags can be reassigned, so disable caching while changing weights. Disk size does not predict peak VRAM.

[Compatible endpoint setup](ATLAS.md#optional-inference) requires separate explicit external consent, including for discovery. In metadata-only mode the provider receives only bounded labels, numeric observations, ephemeral grouping IDs and candidate relationships. It receives no log lines, repository or page prose, source paths, request URLs or captures. These labels can still reveal project behavior. Review sharing policy before opting in. ATLAS planning has independent consent. No external provider was used in the evaluation.

A timeout, invalid JSON, unavailable service, exhausted input budget or unsupported model claim leaves local analysis available. Stopping a task or audit explicitly cancels work. Cancellation does not imply the service immediately released GPU resources. A missing token count means usage was unavailable.

## Investigation strategies · 6D

The separate [FORGE workspace](FORGE.md) can review one current, supported source citation for a confirmed failure. Ambiguous or contradictory handoffs remain withheld. WATSON never starts generation or enables automatic repair. The developer must supply the reproduction, acceptance criteria and a regression check, then separately approve local sharing and isolated preparation.

Choose a strategy in Mission Control or in a saved investigation. Original WATSON remains available with its prior ordering. Deterministic only uses checked rules. AI without retrieval sends compact labels with approval. Lexical, structural, hybrid and reciprocal rank fusion require a registered index. Evidence validation uses the hybrid shortlist when source is enabled. Adaptive investigation starts with lexical evidence and can skip inference for direct findings, gaps or unresolved conflicts. Choose Standard or Deep for optional model use. New strategies use local Ollama only. Without a model, you can still inspect local observations and retrieved ranges.

Review each claim to see its recorded observation, conflicting IDs, alternatives, missing evidence and proposed verification. Original rule candidates remain visible even when review abstains. Optional blind review is available for ambiguous source cases with retries disabled. It cannot promote an answer. Saved investigations may lack a review if created before 6D. See [evaluation](AI_EVALUATION.md) for confidence definitions, controls and measured limitations. [Repair eligibility](REPAIR_READINESS.md) stays false.

## Evidence and limits

- Evidence IDs are local to one audit. New audits retain hashed browser paths, component and error identities, step times, selected pipeline metadata and budget counterexamples. A 6A investigation can use its existing ATLAS index. Earlier audits use area and finding positions when IDs are unavailable. Native event times, indexing times and audit start times are distinguished.
- Shared request paths, recorded source lines, repeated signatures, workflow boundaries, comparable component checks and related pipeline stages provide review leads. Chronology alone creates no link. Two independent failures can remain unrelated. A passing sample beside a budget violation indicates variability and reduces confidence in a consistent slowdown.
- Analysis is bounded to 160 observations and 240 displayed edges. Up to 24 distinct compact observations enter inference within the configured context. At most one lead per mechanism is displayed. Select a smaller group to isolate a repeated mechanism. Unknown checks can remain without a supported explanation.
- Confidence ranges from **Insufficient evidence** through **Plausible** and **Strongly supported**. **Verified by an explicit independent check** is reserved. Current audit engines do not isolate a cause through an independent intervention, so WATSON cannot award that category.
- Audit history retains up to 40 finished audits. The first investigation and seven most recent additional results remain with each audit. Expired artifacts cannot be recovered from an investigation. Index deletion leaves the recorded metadata in the audit. No model training, patching or deployment is included.

See [architecture](AI_ARCHITECTURE.md) for API details and [evaluation](INVESTIGATION_EVALUATION.md) for reproduction.
