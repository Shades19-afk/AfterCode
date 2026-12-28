# Diagnosis handoff · Milestone 6D

**Automatic repair is disabled.** Every new WATSON investigation records a typed `decision.handoff` for a developer reviewing a diagnosis. Older saved investigations can lack the decision object. Feedback, model agreement and user acceptance never change the eligibility flag.

Milestone 7A adds a separate [FORGE proposal review](FORGE.md). An explicit request may use one retained, supported source location with a matching confirmed failure. Additional withholding reasons, conflicting records, unresolved feedback, stale references or an unsupported diagnosis block this route. A developer must provide reproduction, intent and a regression check, then approve local sharing and a disposable copy. This does not promote the diagnosis, authorize a test or modify the inspected repository.

## Reading a handoff

| Field | Meaning |
|---|---|
| `run`, `project` | Audit identity and registered project ID. Anonymous audits have no source authority. |
| `confirmed` | IDs of recorded passes and failures, including observed outcomes. Resolve in this investigation's records. A recorded failure confirms the outcome only. |
| `candidate` | First retained mechanism, or null when no diagnosis survived. The associated confidence and rationale live in the decision. |
| `evidence` | Supporting observation IDs for the candidate, scoped to this run. |
| `ranges` | Checked source references with project, relative path, symbol, chunk ID, start and end lines, evidence ID and SHA-256 revision at review time. An empty list means there is no accepted location. |
| `contradictions` | Observation IDs requiring reconciliation. Unrelated failures can coexist. |
| `verification` | A suggested controlled comparison. No test is scheduled by this field. |
| `eligible`, `withheld` | The schema permits only false. Reasons include missing causal isolation, missing or ambiguous source, competing explanations, contradictions and lack of a supported candidate. |

The Python contracts are in [WATSON models](aftercode/watson/models.py). Review the full claim list, including rejected and downgraded proposals. The original ranking is retained for comparison. The handoff contains no source bodies or model prose.

## Revision and evidence checks

A reference is valid only for its registered project, observation, chunk, symbol, range and content hash. Lookup checks the file admission policy and reopens live source before sharing and after inference. The dashboard rechecks stored references through the existing verification endpoint. A newly stale reference stays in the historical snapshot and cannot open a different revision. Reindex and investigate again after a change. No saved handoff is authorization to act on today's code.

A future consumer would need to revalidate scope and live revisions, isolate a unique relevant location, reconcile conflicting observations, and independently reproduce the mechanism under an unchanged contract with a healthy control. A model can identify a testable hypothesis. Even strongly supported evidence, a recent Git change or a second model vote cannot supply that independent intervention. No current audit provides that proof. Missing source, unsupported hypotheses, ambiguous locations or stale evidence must keep repair withheld.

For the measured limitations see [validation analysis](VALIDATION_ANALYSIS.md) and [evaluation](AI_EVALUATION.md).
