# Retrieval and investigation evaluation · Milestone 6C

On 25 answerable cases, Qwen ranked the right mechanism first in 11 without source and 18 with either retrieval strategy. Lexical search placed the target function first more often than hybrid search (21 vs 19). Both found all 25 within five results. Validation retained all six correct deterministic first choices and gained two, but only three validated first choices paired the right mechanism with a correct source citation. Treat source matches as review leads.

## Design

This is a new paired study on disposable projects. The [6B evaluation](INVESTIGATION_EVALUATION.md) and all earlier results remain separate. Their denominators, evidence and tasks differ.

- [Inputs](benchmarks/retrieval/cases.py) contain 29 inert files in three unfamiliar directory layouts and 32 observations. Each case supplies a project, symptom, native module, check and recorded outcome. There are 25 answerable defects, three healthy controls and four insufficient observations. Cases cover arithmetic, async completion, persistence, component props, transformations, filtering, response shape, loading state, ordering and cross-file logic. Similar names, adjacent irrelevant symbols and misleading frames make location ranking fallible.
- The [offline key](benchmarks/retrieval/oracle.py) defines one target file, symbol and mechanism per answerable case. Neither ranking nor inference loads it. The runner creates native observation objects directly, without executing fixture code. No ranking or prompt adjustments used held-out results. This is an author-created synthetic evaluation. It has no independent human adjudication, deployed histories or evidence that the snippets reproduce live failures.
- **A** runs existing deterministic WATSON on the observation. Its rules use structured evidence and do not interpret the free-text symptom as a general language model would. **B** asks Qwen about the symptom and observation without source. **C** adds BM25 matches. **D** enables hybrid scoring over the same chunks, including path, symbol, stack and dependency signals. These fixtures have no Git history. Embeddings are off.
- **E** validates D's very same proposals against the supplied observation, selected excerpt and mechanism checks. It retains protected deterministic leads and falls back to A when no source proposal survives. The study evaluates that selection policy. The dashboard always keeps local findings visible and lists checked source hypotheses separately. It can skip inference entirely when a direct lead is protected, evidence conflicts or no matches exist.
- The [runner](benchmarks/retrieval/run.py) requests B, C and D once per case in that order, including controls. Only failed observations with sufficient evidence can retrieve excerpts. A pass or missing result can therefore yield the same model input in multiple arms. Identical budgets, no cache, no retries, one local request at a time. Fixed order and a single run per case limit timing and stability comparisons.

## Retrieval

| Strategy | File @1 / @3 / @5 | File MRR | Function @1 / @3 / @5 | Function MRR |
| --- | --- | --- | --- | --- |
| C · Lexical | 22 / 24 / 25 | 0.9233 | 21 / 24 / 25 | 0.9033 |
| D and E · Hybrid | 20 / 23 / 25 | 0.8780 | 19 / 23 / 25 | 0.8580 |

Each count is out of 25. Rank is the first matching chunk among the five returned. A file can occupy multiple ranks. A function requires both the file and symbol. Mean reciprocal rank (MRR) assigns zero when absent. A and B perform no retrieval. E reuses D.

## Diagnosis

| Arm | Top 1 | Top 3 | Correct citations | Unsupported claims | Abstained on controls | Healthy alarms | Lost / gained vs A |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A · Deterministic | 6/25 (24%) | 6/25 (24%) | — | 7/13 (53.8%) | 7/7 | 0/3 | 0 / 0 |
| B · Qwen without retrieval | 11/25 (44%) | 12/25 (48%) | — | 32/44 (72.7%) | 6/7 | 0/3 | 1 / 6 |
| C · Qwen with lexical | 18/25 (72%) | 21/25 (84%) | 8/37 (21.6%) | 40/54 (74.1%) | 6/7 | 0/3 | 0 / 12 |
| D · Qwen with hybrid | 18/25 (72%) | 22/25 (88%) | 10/40 (25%) | 42/55 (76.4%) | 6/7 | 0/3 | 0 / 12 |
| E · Validated hybrid | 8/25 (32%) | 8/25 (32%) | 6/6 (100%) | 8/16 (50%) | 7/7 | 0/3 | 0 / 2 |

[Scoring](benchmarks/retrieval/score.py) counts the target mechanism among the first one or three proposals on answerable cases. Abstention there is a miss. Control abstention covers all seven cases with no supported cause. Lost and gained count changes in first-place correctness relative to A.

Citation correctness is stricter than link integrity. A cited reference must appear in the retrieved set and match the target file and symbol. An invalid alias counts as a miss. A dash means no citations. The unsupported rate counts individual claims with an incorrect mechanism, an invalid or off-target cited location, or a claim on a control. An uncited prediction is evaluated by mechanism. A correct mechanism alone can therefore score even when a cited location is wrong. The product independently verifies project, evidence, chunk ID, range, symbol and live revision. Those checks cannot establish causality.

### What went wrong

- In cases 4 and 15, hybrid ranking elevated a child near the reported frame above the parent passing the wrong props. These were the only first-place retrieval changes. The two strategies returned identical full rankings in 16 of 25 answerable cases. Each supplied 102 excerpts across 26 requests.
- C produced 29 invalid references and D produced 30. These include out-of-scope observation or source numbers. On requests with excerpts, C also made 14 and D made 12 claims without a source. Joint first-choice accuracy requiring the mechanism **and** the target citation was 3/25 for C, 4/25 for D and 3/25 for E.
- E rejected 47 of 55 proposals and protected the deterministic first choice in three cases. Its six surviving citations all located the target. Three of the six still misidentified the mechanism, including two loading-state defects labeled async and a prop mismatch labeled binding. Five more errors came from uncited deterministic binding leads. The validation policy trades away many correct mechanism guesses, and a valid line reference does not prove the proposed explanation.
- B lost the deterministic persistence diagnosis in case 3. C, D and E lost none of the six correct A leads. D proposed causes on an incomplete refresh observation in case 30. E abstained on all seven controls and also on nine answerable defects. The small denominators make generalization unsafe.

## Local execution

**96 genuine calls** used the installed `qwen3.5:4b` through Ollama 0.40.24 on a Windows RTX 4050 Laptop GPU (6,141 MiB). Model digest `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`. Streaming, temperature zero, thinking off, 4,096 context, 512 output limit and a 60-second timeout. No paid provider, model downloads or real project contents. [Recorded results](benchmarks/retrieval/results.json) contain structured predictions, locations, input digest, configuration and measurements. [Metrics](benchmarks/retrieval/metrics.json) can be recomputed offline.

| Arm | Calls | Input tokens | Output tokens | Mean retrieval ms | Mean inference ms |
| --- | --- | --- | --- | --- | --- |
| B | 32 | 5,061 | 764 | — | 15,439.91 |
| C | 32 | 8,410 | 890 | 27.18 | 14,564.97 |
| D | 32 | 8,409 | 903 | 27.28 | 14,561.59 |

A makes no provider calls. E uses D's measurements in the metrics file and incurs zero additional calls. Retrieval includes loading metadata, constructing the in-memory index, ranking and reading live excerpts. Means include control cases and all 32 observations per arm. Timings overlap other regression and browser work and are indicative only.

| Project | Files | First index ms | Unchanged refresh ms |
| --- | --- | --- | --- |
| delta | 12 | 430.81 | 31 |
| north | 8 | 161.38 | 32 |
| studio | 9 | 191.41 | 47 |

All 29 unchanged files reused their parse. The first project includes initial parser loading. These small trees provide no large-repository throughput guarantee.

The runner sampled working sets about every 300 ms during the inference loop. Peaks were 81.0 MiB for Python and 165.1 MiB for processes with Ollama in their name. This build uses a separate `llama-server` process. A supplemental window of 90 samples about half a second apart during the final controls recorded a maximum combined working set of 2,280.8 MiB for Ollama and its runner, including a runner peak of 2,149.6 MiB. `nvidia-smi` reported 5,383 MiB used across the whole GPU during this window. These are sampled maxima. The supplemental window excludes initial loading and cannot establish peak model-only VRAM.

Neither installed model advertised embedding support. A real local capability probe declined Qwen before sending excerpts. The cosine reranking path used a test double. Mocked provider, validation and error-path checks contribute no model measurements.

A separate production browser investigation used three excerpts from a disposable TypeScript project in one genuine Qwen call (237 input tokens, 33 output tokens, 1,922 ms). Both proposals failed validation. WATSON kept the source matches available for review. Keyboard indexing, search, highlighted excerpts, graph navigation, automatic and saved investigations, stale edits, incremental refresh, rebuild and deletion passed across 1366, 820, 390 and 320 px desktop and mobile layouts.

## Reproduction

Use Python 3.12 in the project environment and an already running local Ollama with the installed model for live calls. The first two checks need no model. Use a fresh output filename to preserve the historical measurements.

```powershell
.\.venv\Scripts\python.exe -m pip install -r benchmarks/requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s benchmarks/retrieval -v
.\.venv\Scripts\python.exe benchmarks/retrieval/score.py benchmarks/retrieval/results.json
.\.venv\Scripts\python.exe benchmarks/retrieval/run.py --local-qwen --limit 4 --out benchmarks/retrieval/replay.json
.\.venv\Scripts\python.exe benchmarks/retrieval/run.py --local-qwen --out benchmarks/retrieval/replay.json
.\.venv\Scripts\python.exe benchmarks/retrieval/score.py benchmarks/retrieval/replay.json --out benchmarks/retrieval/replay-metrics.json
.\.venv\Scripts\python.exe benchmarks/retrieval/browser.py qwen3.5:4b
```

The runner atomically saves each completed model arm. Repeat the same unlimited command after interruption. Changed inputs, protocol, model digest, Ollama version or settings require a new file. Keep code and environment fixed while resuming. Incomplete results or missing usage cannot pass scoring. Offline replay reconstructs disposable indexes, checks rankings and citations, and recomputes scores. The browser check requires the production dashboard and Chrome. Omit its model argument for an offline UI check. See [startup and limits](CODE_INTELLIGENCE.md).
