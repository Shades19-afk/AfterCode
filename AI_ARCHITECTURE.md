# ATLAS, WATSON, Code Intelligence and FORGE · 7A

## Reviewed local proposals

[FORGE](FORGE.md) is a hybrid ATLAS registry entry with typed Generate and Generation contracts. It has no automatic audit assignment. It shares the single inference semaphore and local provider transport. A developer approves the exact scope and sparse copy after reviewing a fresh plan. The request uses a single declaration, bounded opt-in supplemental context and a strict replacement schema. The local engine owns file selection, hashes, line locations, diff creation, integrity checks, risk language and error messages. The model has no tools.

The [WATSON handoff](REPAIR_READINESS.md) always withholds automatic repair. A separate explicit request can use a supported, unambiguous, current citation and confirmed failure. Any additional withholding reason blocks that route. The future JudgeInput stores verification requirements with execution and verification fixed to false. See [generation measurements](REPAIR_GENERATION_EVALUATION.md).

## Decision

Extend the existing Audit Centre. `audit.engine.Run` resolves inputs and owns each native execution group, Playwright cancellation and SQLite checkpoints. `atlas.scheduler.Mission` replaces the old serial dispatch loop inside that same worker. There is one writer for each report and one existing `centre_runs` history. A bounded thread-safe queue carries human decisions from FastAPI to the worker. No task broker, vector store or second database is required.

We evaluated [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview). This release has one optional planning pass, a finite DAG and no model-directed continuation or resumable message loop. Python's `graphlib.TopologicalSorter`, asyncio tasks and the existing checkpoint boundary meet these needs. A second graph runtime and persistence mechanism would add lifecycle and Windows packaging work. Revisit if future requirements involve durable multi-turn coordination. The dashboard uses positioned native buttons with SVG edges for at most eleven groups. This preserves keyboard navigation, readable prerequisite labels and horizontal scrolling without a graph editor dependency.

## Contracts

`GET /api/audits/registry` lists typed static descriptors. `mission.tasks` and `mission.outputs[task][agent]` supply the run-specific state, attempt counts, decisions, observations and evidence IDs. A grouped task can include an individually skipped agent. Descriptor dependencies describe shared infrastructure. Task dependencies are actual scheduling edges.

| Agent ID | Capability and adapter | Required access |
| --- | --- | --- |
| project | inspect via Atlas | Local project read |
| sherlock | markers via Sherlock | Local project read |
| orbit | diagnose via supplied CI text | Log read |
| scout | observe via Job | Loopback read, reviewed workflow for interactions |
| tesla | draft via Survey and SemanticPlanner | Read-only SCOUT discovery |
| nexus | verify via NexusJob | Reviewed scenario and expectation |
| pixel | visual via Matrix | Isolated browser and captures |
| bolt | measure via Lab | Isolated laboratory browser |
| watson | investigate via checked local rules and optional structured rankings | Saved evidence read, optional registered source access, explicit inference and source consent with separate external approvals |
| planner | prioritize via structured chat | Explicit metadata consent and separate external opt-in where applicable |

The eight tools are deterministic. The conditional planner is a reasoning agent. WATSON is a hybrid agent registered independently of the eight testing modules. No agent can request a shell, browser script, deployment or patch. Module selection is a closed whitelist. `ToolInput` supplies audit ID, profile, phase and evidence IDs. Validated local targets and consent live in the original request. `ToolOutput` maps coverage, evidence IDs and finding fingerprints. A planner receives `PlanningInput` capability and reference IDs with the corresponding bounded scheduling metadata. Its output must validate as a strict `Proposal`.

Each proposal task must provide a selected ID and capability, objective `investigate`, evidence IDs, expected output `observations`, dependency IDs, seconds, matching `scope` or `reviewed` approval and completion `record_evidence`. Unknown fields, changed permissions, duplicates, cycles, missing mandatory edges, unknown or ineligible dependencies, unselected tasks and excessive budgets fail closed. Validation repeats at human acceptance against remaining time and current tasks. The approved subset gets higher priority, proposed time ceilings and permitted dependencies. Other eligible tasks remain selected. The model cannot satisfy a gate. Failures and rejections retain deterministic scheduling within remaining budgets.

## API and execution

Existing audit requests need no changes. The optional `atlas` object on `POST /api/audits` accepts the strict settings in `aftercode/atlas/contracts.py`. All mutations require the existing local request guard. A sample request for the built-in synthetic project follows.

```json
{
  "modules": ["Atlas", "Sherlock"],
  "directory": "examples/tiny",
  "budget_s": 90,
  "atlas": {
    "mode": "custom",
    "parallel": 2,
    "custom": [
      {"id": "project", "review": true, "priority": 9},
      {"id": "sherlock", "after": ["project"], "timeout": 15}
    ]
  }
}
```

- `GET /api/audits/{id}` returns live or historical checkpoints. `POST /api/audits/{id}/control` takes an action of `pause` or `resume`, or `approve`, `reject` or `cancel-task` with an existing task ID in `task`. Decisions are requests. Check the next recorded event for application. Existing `/cancel` stops the whole audit.
- `POST /api/audits/providers` takes a provider `kind` and `external` consent flag. Connection checks are explicit. Assisted settings additionally require `inference.model` and `inference.share`. Credentials come only from the server environment. See [configuration](ATLAS.md).
- Host groups have a 30-second ceiling, browser groups 90 seconds and planning at most 120 seconds. Settings and remaining wall time can reduce these. Ready tasks run by descending priority in stable order within the slot and reservation limits. The shared desktop survey precedes a selected workflow. Prerequisite failure blocks descendants. Independent tasks continue. Transient read failures can retry up to twice. Browser actions never retry.
- `mission.events` contains sequence, UTC timestamp, elapsed milliseconds, event kind, task ID, state, fixed decision text and evidence IDs. Events cover task_created, agent_assigned, dependency_waiting, approval_required, approved, rejected, execution_started, evidence_collected, finding_generated, retry, paused, resumed, fallback, task_completed, task_failed, task_cancelled, task_skipped and interrupted. Checkpoints persist transitions and periodically capture live counters. An orphaned run is marked interrupted on retrieval. No automatic resume occurs.
- Evidence IDs are scoped by audit ID. Each record contains source engine, time indexed, project ID (null for an unregistered folder), run, type, bounded summary, local artifact or report reference, reliability and related IDs. Shared captures and traces stay in native stores. References can expire. Earlier compatible reports supply up to ten summary labels. The index includes up to 40 findings per area, 32 BOLT measurements and 12 SCOUT artifact references per projection. Full observations stay in their original reports. Relationships are leads for review.

## Provider trust boundary

`atlas.provider.Provider` defines asynchronous discovery, generation and close. HTTP transport is optional. An async client reuses connections across discovery, local metadata checks, generation and bounded retries within a request. Redirects and ambient proxy credentials are disabled. Ollama uses [installed tags](https://docs.ollama.com/api/tags), model metadata checks, [chat](https://docs.ollama.com/api/chat) and [structured output](https://docs.ollama.com/capabilities/structured-outputs). Compatible endpoints use `/models` and `/chat/completions` with JSON mode. Streaming parses NDJSON or SSE, rejects tool calls and requires a terminal marker. The transport caps each response at 512 KiB. Only progress counters and validated structured decisions reach reports. Invalid output is discarded. The test-only provider has no production selector.

## WATSON investigation boundary

An optional `atlas.watson` object adds a terminal ATLAS assignment. It waits for all selected groups to settle, including failures and skips. It shares the reservation, wall clock, cancellation, event timeline and checkpoint writer. The planning model cannot schedule it. Incomplete inputs remain gaps. The assignment stores a reference to the first investigation and does not change any engine verdict. The independent post-audit API never dispatches a test.

- `POST /api/audits/{id}/investigations` accepts `{"mode":"deep","findings":["e3"]}` for a finished audit. Use only finding IDs from that audit, or omit the list for all. Earlier reports support zero-based area/finding positions such as `a0f1`. The server derives the investigation scope from the stored report. It accepts no report content in this request. The same options without a selection apply to automatic investigation. Inference requires an additional `inference` object with the existing provider settings and a fresh sharing decision.
- `POST /api/audits/{id}/investigations/cancel` cancels the active manual request. Use mission controls for automatic work. `POST /api/audits/{id}/investigations/{item}/feedback` accepts a single `feedback` value from useful, incorrect, confirmed and unresolved. Existing local request guards apply. The audit GET and JSON export contain bounded `investigations` history. No training or separate persistence service runs.
- `watson.evidence` projects typed observations from audit areas and ATLAS references. `watson.reasoning` forms scoped relationships and ranks candidate mechanisms. `watson.inference` uses the ATLAS provider, semaphore and consent contracts. It aliases evidence IDs, deduplicates, restricts label vocabulary and admits prompt bytes plus output reserve and overhead. The model may propose only an enumerated mechanism and support IDs. It cannot specify a measurement, source location, confidence, action, free-form text or tool.
- The validator reconstructs relationships from permitted observations, checks evidence membership, required numeric values, conflicts and mechanism-specific prerequisites, and renders local guidance. A model cannot elevate a diagnosis to verified. Feedback is never sent back. See [WATSON](WATSON.md) and the [paired evaluation](INVESTIGATION_EVALUATION.md).

## Code Intelligence boundary

The Audit Centre router mounts the code workspace under `/api/audits/code/{project}`. The project integer resolves through the existing registration store. No endpoint accepts a filesystem root or opens an arbitrary supplied path. Mutating requests and excerpt reads use the same local-origin header guard as audit controls.

| Method and suffix | Purpose |
| --- | --- |
| POST /index | Queue update, rebuild or delete using the action field. A single background worker serializes writes. |
| GET /status | Read progress, current eligible counts, stale indicators and the last scoped Git snapshot. |
| POST /search | Search, browse with offset or focus a chunk ID. Supply query, strategy, top_k, depth, structure and git_weight as needed. Embedding model and share_embeddings are optional local-only controls. |
| POST /verify | Check up to twelve saved citations against the current project and return stale chunk IDs. |
| POST /excerpt | Resolve an exact, current citation to an escaped local display. The response is transient. |

`intelligence.boundary` enforces file policy at discovery and use. `syntax` extracts Python AST and Tree-sitter definitions and structural module sections. `catalog` maintains per-project code_files and code_state in the existing database. Hash comparisons enable parser reuse. A single transaction replaces the metadata snapshot. No source bodies or vectors are stored. `search.Index` constructs an inverted term index and bounded graph from the metadata. Git metadata contributes small ranking adjustments only for already relevant matches. `semantic` can rerank explorer candidates from a separately approved local Ollama embedding request. There is no external embedding transport.

WATSON accepts an optional source object on the existing investigation request. For example, an investigation on registered project 3 can request local matches with `{"mode":"quick","source":{"project":3,"top_k":5}}`. The ID must equal the stored audit project. Unregistered audits cannot borrow an index. Hashed tokens derived from pipeline evidence, assertion metadata, errors and rule fields supplement route identities, source location hashes and a transient optional query. The source query and sharing decisions stay out of saved ATLAS policy snapshots.

Model-assisted source retrieval requires inference.share plus source.share. Compatible requests additionally require inference.external and source.external. The optional model receives a bounded subset of the symptom, observation labels and source excerpts as untrusted input. Only enumerated mechanisms and numeric observation and chunk aliases can return. The service resolves aliases within the permitted selection, checks mechanism-specific syntax and rechecks file hashes and index membership around inference. It stores local explanatory text, references and disagreements alongside the existing diagnosis. Neither the model nor a source match can confer verified confidence, broaden scope, execute a tool or modify the project. [Limits and operator instructions](CODE_INTELLIGENCE.md) and [evaluation](RETRIEVAL_EVALUATION.md) cover the implemented subset.

## Attribution and adaptive investigation · 6D

The investigation request adds `strategy` and `second_opinion`. The default `legacy` path preserves existing consent and scoring behavior. New strategies are local only. Select `deterministic`, `ai`, `lexical`, `structural`, `hybrid`, `fusion`, `validated` or `adaptive`. Explicit retrieval strategies require a scoped project. Quick mode remains local. A source-enabled provider request still needs both sharing decisions. The optional blind second reading requires validated or adaptive source inference, retries off and time remaining within the original limit.

- `intelligence.ranking` builds bounded lists from existing metadata. Structural search selects hybrid results with structural signals. Reciprocal rank fusion sums reciprocal ranks with constant 60 across lexical and structural lists. Adaptive retrieval favors lexical order, promotes one exact symbol if unique, uses structural fallback and may narrow the list to three on a large first-score margin. Semantic reranking remains a separately approved explorer option.
- `watson.attribution` checks scope, confirmed failures, gaps, detector specificity, cross-engine agreement, contrary outcomes, match availability and time. For adaptive routing a failure already covered by a specific detector does not itself require a call. An unrelated unaccounted failure can still merit review. The route records whether direct source signals were available. The prompt uses the original bounded aliases.
- `watson.investigation` reopens authorized excerpts around inference and limits optional blind review to a second reading of reversed excerpts without the first answer. A competing supported attribution can withhold a proposal. Agreement cannot raise support. Each accepted or rejected item has its own explanation, evidence references, missing observations, contrary records and next check. Original WATSON retains its ranking and adds a review of the returned claims. Its earlier internal proposal gates are unchanged.
- The additional `decision` payload separates original hypotheses from claim decisions and a [typed handoff](REPAIR_READINESS.md). The ranked integers index that decision's claims. Source syntax and symptom tests are heuristic. No eligibility flag can become true.
- `GET /api/audits/evaluation` loads the fixed synthetic history and completed report files under `benchmarks/evaluation`. No project, prompt, provider or file path is accepted. Missing studies have no estimated scores. Neither evaluation nor future labels are imported by routing or planning.

See [evaluation](AI_EVALUATION.md) for the frozen experiment and [prior failures](VALIDATION_ANALYSIS.md) for why reference resolution and attribution are separate checks.

## Extending safely

1. Add a strict module and eligibility rule to the Audit Centre only when a real adapter exists. Register its descriptor, schema, permissions, resource class, timeout, prerequisites and recovery behavior in `atlas/registry.py`. Use an existing execution group when sharing a browser boundary.
2. Bind the adapter in `Run.perform`, using validated local arguments only. Project its coverage and findings through audit evidence and add a bounded reference mapping in `atlas/evidence.py`. Add task ID selection to Mission Control. Test cancelled, missing, incomplete and confirmed paths on disposable inputs.
3. A new provider must implement the protocol, have an explicit allowed configuration and transport policy, pass the same proposal validator and respect cancellation, usage limits and consent. Exercise malformed and hostile responses with mock transport first.
4. Preserve the [5D baseline](AI_BASELINE.md). The disposable replay stages the original coordinator and routes, then verifies every sealed source and design hash before scoring. Milestone 6A introduces no change to measured detection rates.
