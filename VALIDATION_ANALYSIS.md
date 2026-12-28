# Validation analysis · 6D

Before changing ranking or validation, I replayed the [6B](INVESTIGATION_EVALUATION.md) and [6C](RETRIEVAL_EVALUATION.md) results offline. The five original replay tests passed. The [reconstruction](benchmarks/evaluation/history.py) checks every saved rejection count and derives decision paths from the original scoped observations, saved candidate references and inert source fixtures. It writes a [separate report](benchmarks/evaluation/history.json). No historical predictions, rankings or scores changed.

## Why correct candidates disappeared

**6B.** Validation kept all 17 correct hybrid first choices, recovered three and retained all 23 targets in the first three. Among 25 actual proposals, 13 target mechanisms and six secondary mechanisms survived. Five off-target claims lacked a supporting detector. Case 8 proposed the target with inadequate joint evidence, so the checked local lead restored it. Cases 1, 2 and 20 lost a correct deterministic first choice because valid model candidates took precedence over local ranking. Each secondary mechanism had admissible evidence, but the returned order was wrong. All nine controls and gaps ended without a diagnosis. The original score separates six gaps and three healthy controls.

**6C.** Eight of 18 correct hybrid first choices survived. Four correct first proposals had an invalid observation or excerpt alias (2, 10, 11, 13). Six supplied no source (5, 6, 7, 14, 17, 23). No protected deterministic override caused those losses. All three protected cases were correct. Five weak binding fallbacks (5, 6, 10, 17, 21) were wrong. Cases 8 and 16 passed the broad async syntax test for loading-state defects. In case 24 a generic binding test accepted a prop error. Nine answerable cases and all seven controls ended in abstention.

Among 55 hybrid proposals, the alias gate rejected 17 target and 13 off-target mechanisms. Missing source rejected eight target and seven off-target mechanisms. Syntax rejected two off-target proposals. Of eight surviving proposals, protection kept the local result over two target proposals. The six emitted citations were all on target, yet three explanations were wrong. D never offered the target in cases 8, 18 and 21. Including lower ranks, 14 cases lost a target present before validation. The archive collapsed invalid observation and source numbers into the same sentinel. It cannot identify which of those two numbers failed. The trace reports that combined gate and never fabricates missing aliases.

**Retrieval.** Every target function was in the first five. In cases 4 and 15 the original hybrid line and path bonuses elevated the child at the reported frame above the parent supplying the wrong property. The first function fell from 21/25 to 19/25. Aggregate Top 1 mechanism accuracy stayed at 18/25. A trace location indicates where to look and may only identify a downstream symptom. This motivated lexical-first routing, optional structural signals, a separate mechanism check and explicit withheld claims. The [new comparison](AI_EVALUATION.md) evaluates those choices on fresh cases.

## Case traces

A dash means no returned diagnosis. Each proposal is marked relative to the primary target. A secondary mechanism can be supported and still be off target. Local fallback describes a deterministic candidate, including the original hybrid fallback in 6B. Repeated proposals are counted separately. Rank notes indicate non-first retrieval. See Mission Control → AI Evaluation for each arm's evidence and references.

### 6B

| Case | Target | Rules | Hybrid C | Validated D | Reconstructed decisions |
|---:|---|---|---|---|---|
| 1 | request | request, binding | dependencies, binding | binding, request | dependencies (off target) → no supporting observation · binding (off target) → accepted · ranking error · target absent before validation · correct local first displaced |
| 2 | acknowledgement | acknowledgement, persistence | persistence, acknowledgement | persistence, acknowledgement | persistence (off target) → accepted · acknowledgement (correct) → accepted · ranking error · correct local first displaced |
| 3 | runtime | runtime | runtime | runtime | model abstained, local fallback |
| 4 | dependencies | dependencies | dependencies | dependencies | dependencies (correct) → accepted |
| 5 | calculation | calculation | calculation | calculation | calculation (correct) → accepted |
| 6 | persistence | persistence | persistence | persistence | persistence (correct) → accepted |
| 7 | latency | latency | acknowledgement, latency | latency | acknowledgement (off target) → no supporting observation · latency (correct) → accepted |
| 8 | layout | layout | layout | layout | layout (correct) → joint evidence |
| 9 | runtime | runtime, layout | runtime, layout | runtime, layout | model abstained, local fallback |
| 10 | compilation | compilation | compilation | compilation | model abstained, local fallback |
| 11 | Abstain | — | persistence | — | model abstained, local fallback · appropriate abstention |
| 12 | Abstain | — | — | — | appropriate abstention |
| 13 | Abstain | — | — | — | appropriate abstention |
| 14 | request | request | exception, dependencies | request | exception (off target) → no supporting observation · dependencies (off target) → no supporting observation · target absent before validation |
| 15 | binding | binding, request | binding, request | binding, request | binding (correct) → accepted · request (off target) → accepted |
| 16 | dependencies | dependencies, runtime | dependencies, runtime | dependencies, runtime | dependencies (correct) → accepted · runtime (off target) → accepted |
| 17 | calculation | calculation, ordering | calculation, ordering | calculation, ordering | calculation (correct) → accepted · ordering (off target) → accepted |
| 18 | ordering | ordering | ordering | ordering | ordering (correct) → accepted |
| 19 | latency | latency | exception | latency | exception (off target) → no supporting observation · target absent before validation |
| 20 | latency | latency, duplicate | duplicate | duplicate, latency | duplicate (off target) → accepted · ranking error · target absent before validation · correct local first displaced |
| 21 | layout | layout | layout | layout | model abstained, local fallback |
| 22 | exception | exception | exception | exception | exception (correct) → accepted |
| 23 | configuration | configuration | configuration | configuration | model abstained, local fallback |
| 24 | binding | binding | binding | binding | binding (correct) → accepted |
| 25 | Abstain | — | binding | — | model abstained, local fallback · appropriate abstention |
| 26 | Abstain | — | — | — | appropriate abstention |
| 27 | Abstain | — | — | — | appropriate abstention |
| 28 | Abstain | — | — | — | appropriate abstention |
| 29 | Abstain | — | — | — | appropriate abstention |
| 30 | Abstain | — | — | — | appropriate abstention |
| 31 | compilation | compilation | compilation | compilation | compilation (correct) → accepted |
| 32 | duplicate | duplicate | duplicate | duplicate | duplicate (correct) → accepted |

### 6C

| Case | Target | Rules | Hybrid D | Validated E | Reconstructed decisions |
|---:|---|---|---|---|---|
| 1 | calculation | calculation | calculation, calculation | calculation | specific local lead protected · calculation (correct) → protected fallback · calculation (correct) → invalid evidence/source alias |
| 2 | async | — | async, loading | — | async (correct) → invalid evidence/source alias · loading (off target) → invalid evidence/source alias · inappropriate abstention |
| 3 | persistence | persistence | persistence, binding | persistence | persistence (correct) → invalid evidence/source alias · binding (off target) → invalid evidence/source alias · local fallback |
| 4 | props | — | filter, binding, props | — | D target rank 2 · filter (off target) → missing source · binding (off target) → invalid evidence/source alias · props (correct) → invalid evidence/source alias · inappropriate abstention |
| 5 | transformation | binding | transformation, binding | binding | transformation (correct) → missing source · binding (off target) → missing source · local fallback · wrong mechanism |
| 6 | filter | binding | filter, calculation | binding | filter (correct) → missing source · calculation (off target) → invalid evidence/source alias · local fallback · wrong mechanism |
| 7 | response | — | response, transformation, binding | — | response (correct) → missing source · transformation (off target) → invalid evidence/source alias · binding (off target) → invalid evidence/source alias · inappropriate abstention |
| 8 | loading | — | async, exception | async | async (off target) → accepted · exception (off target) → syntax mismatch · wrong mechanism · target absent before validation |
| 9 | calculation | — | calculation, calculation, calculation | calculation | C target rank 3 · D target rank 5 · calculation (correct) → invalid evidence/source alias · calculation (correct) → invalid evidence/source alias · calculation (correct) → accepted |
| 10 | calculation | binding | calculation, calculation, calculation | binding | C target rank 4 · D target rank 4 · calculation (correct) → invalid evidence/source alias · calculation (correct) → invalid evidence/source alias · calculation (correct) → invalid evidence/source alias · local fallback · wrong mechanism |
| 11 | calculation | — | calculation, calculation | — | C target rank 2 · D target rank 2 · calculation (correct) → invalid evidence/source alias · calculation (correct) → invalid evidence/source alias · inappropriate abstention |
| 12 | persistence | persistence | persistence, transformation | persistence | persistence (correct) → missing source · transformation (off target) → invalid evidence/source alias · local fallback |
| 13 | async | — | async, persistence, calculation | — | async (correct) → invalid evidence/source alias · persistence (off target) → invalid evidence/source alias · calculation (off target) → missing source · inappropriate abstention |
| 14 | transformation | — | transformation, transformation | — | transformation (correct) → missing source · transformation (correct) → invalid evidence/source alias · inappropriate abstention |
| 15 | props | — | binding, props | — | D target rank 2 · binding (off target) → invalid evidence/source alias · props (correct) → missing source · inappropriate abstention |
| 16 | loading | — | async, loading | async | async (off target) → accepted · loading (correct) → invalid evidence/source alias · wrong mechanism |
| 17 | filter | binding | filter | binding | filter (correct) → missing source · local fallback · wrong mechanism |
| 18 | response | — | — | — | inappropriate abstention · target absent before validation |
| 19 | ordering | ordering | ordering, ordering | ordering | specific local lead protected · ordering (correct) → protected fallback · ordering (correct) → invalid evidence/source alias |
| 20 | async | exception | async, exception | async | async (correct) → accepted · exception (off target) → syntax mismatch |
| 21 | filter | binding | — | binding | local fallback · wrong mechanism · target absent before validation |
| 22 | persistence | persistence | persistence, calculation, calculation | persistence | persistence (correct) → accepted · calculation (off target) → invalid evidence/source alias · calculation (off target) → invalid evidence/source alias |
| 23 | transformation | — | transformation, calculation | — | transformation (correct) → missing source · calculation (off target) → missing source · inappropriate abstention |
| 24 | props | binding | binding, props | binding | binding (off target) → accepted · props (correct) → invalid evidence/source alias · wrong mechanism |
| 25 | ordering | ordering | ordering, binding, calculation | ordering | C target rank 2 · D target rank 2 · specific local lead protected · ordering (correct) → invalid evidence/source alias · binding (off target) → invalid evidence/source alias · calculation (off target) → invalid evidence/source alias · local fallback |
| 26 | Abstain | — | — | — | appropriate abstention |
| 27 | Abstain | — | — | — | appropriate abstention |
| 28 | Abstain | — | — | — | appropriate abstention |
| 29 | Abstain | — | — | — | appropriate abstention |
| 30 | Abstain | — | loading, calculation, persistence | — | loading (off target) → missing source · calculation (off target) → missing source · persistence (off target) → missing source · appropriate abstention |
| 31 | Abstain | — | — | — | appropriate abstention |
| 32 | Abstain | — | — | — | appropriate abstention |

## Reproduce

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s benchmarks/watson -v
.\.venv\Scripts\python.exe -m unittest discover -s benchmarks/retrieval -v
.\.venv\Scripts\python.exe benchmarks/evaluation/history.py
```
