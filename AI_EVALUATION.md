# AI evaluation · Milestone 6D

**Keep original WATSON as the default.** On the new set, original validated hybrid returned 15 correct first choices among 32 answerable cases. Individual review returned 11 and adaptive investigation returned nine. Both new approaches sharply reduced unsupported claims but missed useful leads. They remain explicit investigation options. The raw hybrid model had the best mechanism recall and made many unsupported claims. Its unchecked answers are confined to the evaluation.

Open **Audit Centre → Mission Control → AI Evaluation**. Switch between 6B, 6C and 6D, choose a measure and inspect a case and method. Tables display recorded results only. This view does not run a model. [Validation analysis](VALIDATION_ANALYSIS.md) reconstructs all 64 earlier cases. [Repair readiness](REPAIR_READINESS.md) describes why every diagnosis remains ineligible.

## Interpreting confidence

- **Confirmed observation** records an actual pass or failure. A direct observation can coexist with a conflicting result.
- **Strongly supported diagnosis** requires confirmed evidence and a specific deterministic detector or cross-engine corroboration. The rule establishes a condition, with causation still open.
- **Likely diagnosis** is a supported inference tied to an eligible failed observation, a reviewed source range, a matching symptom and compatible behavior in the excerpt. The behavior checks use patterns and can miss aliases or misread code.
- **Investigative hypothesis** identifies a plausible lead that still needs a discriminator. Competing supported explanations on the same evidence stay available for review.
- **Insufficient information** withholds a conclusion and suggests a controlled check. Unsupported and contradicted claims remain separately inspectable. They cannot confer confidence on other claims.

## Fresh experiment

Five development cases in a separate project exercised the runner and route gates (nine genuine calls, excluded). The [frozen candidate and inputs](benchmarks/evaluation/freeze.json) precede the first held-out invocation. A separate [answer key](benchmarks/evaluation/answers.py) is imported only for offline scoring. Its digest is checked by the replay suite. The runner binds the model, schema, settings, split, prompt, scoped records, ordered chunk IDs and revisions to each response key. The same response can be replayed across methods only when those inputs agree. Development used a pre-freeze runner with blocking memory sampling. Its archived timing is incomparable.

[40 synthetic cases](benchmarks/evaluation/heldout.py) use 36 inert files in three unrelated layouts. Thirty-two have a designated primary mechanism, file and function. Two include separate independent failures. Controls comprise two contradictory checks, three cases without sufficient evidence and three healthy outcomes. Cases cover asynchronous data and event order, stale state, arithmetic, filtering, persistence, cross-file dependencies, API responses, rendering, loading and component props. Synthetic typed observations bypass discovery. These small snapshots and labels were authored together. They have no independent human adjudication, repeated trials or production histories.

- A uses the original deterministic candidates and validation. B sees the free-text symptom and compact observation rows. C and D add original BM25 and original hybrid excerpts respectively. These unvalidated arms are experimental. Deterministic mappings have less expressive input than the model.
- E replays D through the original reference and syntax checks, protection and local fallback. F reviews exactly D's response claim by claim. G uses adaptive retrieval and routes only unresolved confirmed failures to inference. It can reuse C or D when the request is identical. No extra blind review was enabled for this paired comparison.
- All eligible model requests use the installed local Qwen3.5 4B through Ollama 0.40.24. Temperature zero, thinking off, streaming, 4,096 context, 512 output limit, timeout 60 seconds, no retries, one concurrent request. No embedding calls, model downloads or external providers. The discovery and semantic fallback limitations from [6C](RETRIEVAL_EVALUATION.md) still apply.
- [Recorded responses](benchmarks/evaluation/results.json) retain structured proposals, aliases, revision references and usage. [Offline replay](benchmarks/evaluation/score_study.py) reconstructs every input, rechecks every ranking and decision and produces the [dashboard report](benchmarks/evaluation/report.json). Failing or partial runs cannot score.

## Accuracy and coverage

| Method | Top 1 | 95% interval | Top 3 | Coverage | Top 1 when answered | Gained / lost vs A |
|---|---|---|---|---|---|---|
| A · Original rules | 12/32 (37.5%) | 22.9%–54.8% | 12/32 (37.5%) | 20/32 (62.5%) | 12/20 (60.0%) | 0 / 0 |
| B · Qwen alone | 15/32 (46.9%) | 30.9%–63.5% | 17/32 (53.1%) | 22/32 (68.8%) | 15/22 (68.2%) | 10 / 7 |
| C · Original lexical | 18/32 (56.3%) | 39.3%–71.8% | 22/32 (68.8%) | 30/32 (93.8%) | 18/30 (60.0%) | 11 / 5 |
| D · Original hybrid | 19/32 (59.4%) | 42.3%–74.5% | 23/32 (71.9%) | 31/32 (96.9%) | 19/31 (61.3%) | 12 / 5 |
| E · Original validation | 15/32 (46.9%) | 30.9%–63.5% | 16/32 (50.0%) | 23/32 (71.9%) | 15/23 (65.2%) | 4 / 1 |
| F · Claim review | 11/32 (34.4%) | 20.4%–51.7% | 11/32 (34.4%) | 12/32 (37.5%) | 11/12 (91.7%) | 5 / 6 |
| G · Adaptive | 9/32 (28.1%) | 15.6%–45.4% | 9/32 (28.1%) | 10/32 (31.3%) | 9/10 (90.0%) | 3 / 6 |

Top k counts the designated primary mechanism within the first k returned claims. Abstentions on answerable cases miss. Coverage counts answerable cases receiving any diagnosis. Conditional accuracy restricts the denominator to those responses. Wilson 95% intervals describe individual Top 1 proportions. The same inputs recur across methods and cases share repositories. These intervals are descriptive, with no significance claim.

| Method | Correct mechanism and source first | Resolved citations | On-target citations | Supported claims | Unsupported claims | Source review decisions correct |
|---|---|---|---|---|---|---|
| A · Original rules | 0/32 (0.0%) | — | — | 14/22 (63.6%) | 8/22 (36.4%) | — |
| B · Qwen alone | 0/32 (0.0%) | — | — | 17/58 (29.3%) | 41/58 (70.7%) | — |
| C · Original lexical | 5/32 (15.6%) | 14/33 (42.4%) | 13/33 (39.4%) | 16/69 (23.2%) | 53/69 (76.8%) | — |
| D · Original hybrid | 7/32 (21.9%) | 14/31 (45.2%) | 14/31 (45.2%) | 19/76 (25.0%) | 57/76 (75.0%) | — |
| E · Original validation | 5/32 (15.6%) | 9/9 (100.0%) | 9/9 (100.0%) | 18/26 (69.2%) | 8/26 (30.8%) | — |
| F · Claim review | 6/32 (18.8%) | 6/6 (100.0%) | 6/6 (100.0%) | 13/13 (100.0%) | 0/13 (0.0%) | 76/76 (100.0%) |
| G · Adaptive | 4/32 (12.5%) | 4/4 (100.0%) | 4/4 (100.0%) | 11/11 (100.0%) | 0/11 (0.0%) | 55/56 (98.2%) |

A resolved citation must point to a returned file and symbol associated with the cited observation. On-target also requires the scoring location. For example, a correct location can accompany an incorrect explanation. A supported claim requires the target mechanism with its observation and, when cited, the target source. A secondary dependency or runtime observation in cases 31–32 is admissible for its own mechanism without a source. An uncited mechanism can score on the observation alone. The joint column requires both a correct first mechanism and a target source. A dash denotes no eligible items.

Review accuracy compares retain/withhold decisions against the source claim key before deduplication. This measure includes many easy rejections. F received 40 unknown observation aliases, 21 missing or mismatched source aliases, four behavior mismatches, one non-discriminating symptom and one contradiction. Nine proposals passed the source tests, including repeated proposals. Six distinct source-backed diagnoses were returned. The perfect decision score on these proposals does not establish general reliability.

| Method | Appropriate abstention | All abstentions | Healthy alarms | Wrong first / all cases | Wrong replacement of correct A | Wrong return to A over correct D |
|---|---|---|---|---|---|---|
| A · Original rules | 8/8 (100.0%) | 20/40 (50.0%) | 0/3 (0.0%) | 8/40 (20.0%) | 0/12 (0.0%) | — |
| B · Qwen alone | 8/8 (100.0%) | 18/40 (45.0%) | 0/3 (0.0%) | 7/40 (17.5%) | 4/12 (33.3%) | — |
| C · Original lexical | 5/8 (62.5%) | 7/40 (17.5%) | 0/3 (0.0%) | 15/40 (37.5%) | 4/12 (33.3%) | — |
| D · Original hybrid | 5/8 (62.5%) | 6/40 (15.0%) | 0/3 (0.0%) | 15/40 (37.5%) | 4/12 (33.3%) | — |
| E · Original validation | 8/8 (100.0%) | 17/40 (42.5%) | 0/3 (0.0%) | 8/40 (20.0%) | 1/12 (8.3%) | 3/19 (15.8%) |
| F · Claim review | 8/8 (100.0%) | 28/40 (70.0%) | 0/3 (0.0%) | 1/40 (2.5%) | 1/12 (8.3%) | 0/19 (0.0%) |
| G · Adaptive | 8/8 (100.0%) | 30/40 (75.0%) | 0/3 (0.0%) | 1/40 (2.5%) | 1/12 (8.3%) | 0/19 (0.0%) |

Wrong replacement counts a returned wrong primary over a correct deterministic first choice. An abstention counts as lost accuracy but does not constitute a replacement. The last column separately counts validation returning the original, wrong deterministic first claim when D's primary was correct. E did so on 18, 19 and 25. Both new methods preserved six of the twelve correct deterministic first choices. They abstained on 5, 6, 12, 24 and 29, and preferred the supported but secondary dependency finding in 31. That explains the one wrong primary despite no unsupported emitted claims. G missed the correctly attributed leads F retained on 13 and 15. The new policies still need better coverage on weak but correct detector signals.

## Retrieval ablations

| Ranking | File @1 / @3 / @5 | Function @1 / @3 / @5 | File / function MRR | Target chunks / all | Named chunks | Sum of distinct files per case |
|---|---|---|---|---|---|---|
| structural | 13 / 16 / 17 | 11 / 14 / 15 | 0.4594 / 0.3969 | 15/42 (35.7%) | 40 | 38 |
| exact | 11 / 14 / 14 | 11 / 14 / 14 | 0.3906 / 0.3906 | 14/21 (66.7%) | 21 | 20 |
| fusion | 29 / 32 / 32 | 29 / 32 / 32 | 0.9427 / 0.9427 | 32/112 (28.6%) | 107 | 64 |
| functions | 30 / 32 / 32 | 29 / 32 / 32 | 0.9688 / 0.9531 | 32/104 (30.8%) | 104 | 66 |
| diverse | 30 / 32 / 32 | 29 / 32 / 32 | 0.9688 / 0.9479 | 32/104 (30.8%) | 102 | 73 |
| adaptive | 30 / 32 / 32 | 30 / 32 / 32 | 0.9688 / 0.9688 | 32/95 (33.7%) | 90 | 62 |
| original lexical | 30 / 32 / 32 | 29 / 32 / 32 | 0.9688 / 0.9531 | 32/104 (30.8%) | 99 | 65 |
| original hybrid | 28 / 31 / 32 | 28 / 31 / 32 | 0.9281 / 0.9281 | 32/112 (28.6%) | 107 | 64 |
| hybrid without proximity | 28 / 31 / 32 | 28 / 31 / 32 | 0.9281 / 0.9281 | 32/104 (30.8%) | 99 | 65 |
| hybrid before evidence merge | 28 / 31 / 32 | 28 / 31 / 32 | 0.9281 / 0.9281 | 32/115 (27.8%) | 110 | 64 |

Counts use 32 answerable cases and the first five chunks. MRR assigns zero when missing. Target chunk share is a narrow relevance proxy that excludes potentially useful callers. The frozen shortlists contained no duplicate same-file ranges. All structural strategies operate on bounded candidates. Original hybrid adds file, frame, exact symbol and dependency scores. Structural keeps only results with structural signals. Exact isolates symbol matches. Fusion combines lexical and structural ranks. Functions promotes named definitions. Diverse prioritizes distinct files. Adaptive prioritizes a unique exact symbol and may reduce k to three. Its 95 chunks retained all target functions within three, but improved localization did not improve primary diagnosis accuracy. Existing Git history weighting was inactive in these snapshots. Real embeddings were unavailable.

The final two rows are supplemental offline comparisons. The scorer first reproduces D's recorded shortlist. Setting graph depth to zero removed eight returned chunks in aggregate and left file and function recall unchanged. Allowing the same chunk to appear under multiple observation IDs introduced four duplicate ranges. Merging those repeated references kept recall unchanged. These comparisons quantify retrieval only. No extra model calls were made, and no candidate or original score changed.

## Cost and hardware

| Method | Logical calls | Input tokens | Output tokens | Median ms | p95 ms |
|---|---|---|---|---|---|
| A · Original rules | 0 | 0 | 0 | — | — |
| B · Qwen alone | 40 | 6417 | 972 | 2625 | 4672 |
| C · Original lexical | 40 | 10146 | 1130 | 4297 | 7094 |
| D · Original hybrid | 40 | 10367 | 1227 | 2758 | 6203 |
| E · Original validation | 40 | 10367 | 1227 | 2758 | 6203 |
| F · Claim review | 40 | 10367 | 1227 | 2758 | 6203 |
| G · Adaptive | 27 | 6734 | 891 | 4172 | 7234 |

The held-out experiment executed **96 unique requests**, 21,763 input tokens and 2,844 output tokens. E and F incurred no additional inference. The table assigns original usage and latency to each method consuming the response. Median and nearest-rank p95 use invoked requests, excluding skips, retrieval and offline replay. Differences on shared requests reflect case mix and cache reuse. The fixed case order and concurrent checks can affect timing.

Windows, Python 3.12.10, NVIDIA RTX 4050 Laptop GPU (6,141 MiB), Q4_K_M, model digest `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`. During inference, the Python peak sampled working set was 85.6 MiB. Combined Ollama and llama-server peak was 3021.6 MiB. Sampling used a background thread and a half-second sleep after each process scan. Windows enumeration can take several seconds. These are sampled host working sets, excluding GPU memory and potentially brief peaks. Historical studies sampled different process sets.

A separate Chrome 159 end-to-end check on a disposable page recorded a failed SCOUT assertion. Adaptive WATSON sent one scoped TypeScript excerpt to local Qwen (206 input and 33 output tokens in 1,719 ms). It rejected both proposals and reported insufficient information. A warning-only log correctly triggered no adaptive call. The UI check covered three studies, five metric views, keyboard navigation, case selection, repair withholding and reload at widths of 1366, 820, 390 and 320 px. Mock providers exercised invalid references, stale source and blind review in tests. They contributed no evaluation measurements.

## Reproduction

Start with [local setup](CODE_INTELLIGENCE.md) and the existing installed model. From the repository root, the unit replay and scoring commands are offline. The runner requires explicit local inference. Keep the published filenames unchanged.

```powershell
.\.venv\Scripts\python.exe -m pip install -r benchmarks/requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s benchmarks/evaluation -v
.\.venv\Scripts\python.exe benchmarks/evaluation/score_study.py benchmarks/evaluation/results.json --out benchmarks/evaluation/rescored.json
.\.venv\Scripts\python.exe benchmarks/evaluation/run_study.py --local-qwen --split development --out benchmarks/evaluation/dev-replay.json
.\.venv\Scripts\python.exe benchmarks/evaluation/run_study.py --local-qwen --split heldout --limit 4 --out benchmarks/evaluation/replay.json
.\.venv\Scripts\python.exe benchmarks/evaluation/run_study.py --local-qwen --split heldout --out benchmarks/evaluation/replay.json
.\.venv\Scripts\python.exe benchmarks/evaluation/score_study.py benchmarks/evaluation/replay.json --out benchmarks/evaluation/replay-report.json
.\.venv\Scripts\python.exe benchmarks/evaluation/browser.py qwen3.5:4b
```

The runner checkpoints after each arm. Repeat the unlimited command with the same output path to resume. Changed conditions require a fresh file. Held-out replay refuses drift from the packaged freeze. Keep later studies separate. The production browser check uses an isolated project and local page. Omit the final model argument to run without inference.
