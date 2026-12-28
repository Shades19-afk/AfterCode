# WATSON investigation evaluation · 6B

**Local rules ranked the intended mechanism first more often than Qwen on this suite.** Validation removed unsupported returned claims here, but could still prioritize a plausible secondary cause. This is a controlled test of interpretation after evidence collection. It does not measure defect discovery, production root cause accuracy or the effect of a repair.

## Observed results

All 32 [controlled cases](benchmarks/watson/cases.py) completed. The separate [scoring key](benchmarks/watson/oracle.py) specifies 23 answerable cases, six requiring abstention and three healthy controls. [Recorded results](benchmarks/watson/results.json) include claims, citations, relationships, latency, usage and per-arm aggregates. No AI cases are pending.

| Arm | Top 1 | Top 3 | Valid citations | Unsupported claims | Incorrect links | Appropriate abstentions | Healthy alarms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A · deterministic | 23/23 (100%) | 23/23 (100%) | 33/33 | 0/30 | 0/9 | 6/6 | 0/3 |
| B · Qwen on selected observations | 6/23 (26.1%) | 8/23 (34.8%) | 11/22 | 12/21 | 0/1 | 6/6 | 0/3 |
| C · correlation plus Qwen | 17/23 (73.9%) | 19/23 (82.6%) | 27/36 | 8/33 | 1/10 | 4/6 | 0/3 |
| D · hybrid plus validation | 20/23 (87.0%) | 23/23 (100%) | 33/33 | 0/30 | 0/9 | 6/6 | 0/3 |

| Arm | Model generations | Input tokens | Output tokens | Mean inference time per case |
| --- | ---: | ---: | ---: | ---: |
| A | 0 | 0 | 0 | 0 |
| B | 32 | 6,175 | 416 | 13,902 ms |
| C | 32 | 6,683 | 449 | 12,961 ms |
| D | Same 32 as C | 6,683 | 449 | 12,961 ms |

64 real local generations were performed. D replays the same hybrid proposal as C, including its latency and usage. C fell back to local leads on seven abstentions. D recorded ten fallbacks and rejected six proposed claims. On cases 1, 2 and 20, D preferred view binding over request failure, persistence over premature acknowledgement, and duplicate requests over latency respectively. Each first choice had some evidence. Validation cannot resolve all such rankings.

Windows, Python 3.12.10, Ollama 0.40.24, installed `qwen3.5:4b` digest `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`. The service reported 100% GPU placement with 4096 context. One generation at a time, temperature 0, thinking off, structured JSON, streaming, 512 output tokens, 45 seconds per request, cache off, no retries. Sampled peak working sets were 71.1 MiB for the benchmark Python process and 131.8 MiB summed across visible Ollama-named processes at roughly 250 ms intervals. These figures exclude GPU memory and may miss separate runners or brief peaks. Other checks ran concurrently. Times include admission, metadata requests and transport.

A separate Chrome 159 dashboard investigation on an isolated synthetic install conflict returned a validated model lead in one local call with 222 input and 15 output tokens in 12,016 ms. This check is excluded from the table.

## Protocol and limitations

The cases exercise API failures and UI symptoms, pre-refresh messages, runtime and dependency incompatibilities, calculation and ordering contracts, persistence, slow operations, obstruction, independent simultaneous findings, misleading exits, contradictory observations, missing measurements and healthy controls. These are manually authored normalized records. They bypass browser and log discovery. The author supplied both examples and labels. Several detector codes strongly suggest a mechanism. Many cases have only one or two observations, and label order can favor the deterministic tie-break. The perfect A score is specific to this small regression set. An independent holdout, richer incident traces and human intervention checks would be necessary to assess generalization.

B receives raw selected **structured** rows with local aliases, without graph edges or candidate rankings. C adds deterministic edges and candidates, using the local ranking if the model abstains. D independently checks the citations and required observations, rejects invalid proposals, fills unused ranks from checked local leads and treats unresolved conflicts as insufficient. A uses checked deterministic candidates alone. All arms use the same cases. Both model prompts have the same configured budgets, including on healthy cases where the application normally skips inference. The oracle is never part of either prompt. The unvalidated arms exist only in the benchmark.

- Top-k requires the designated target among the first k returned mechanisms. Abstentions on answerable cases are misses. An insufficient-evidence lead does not count as a diagnosis.
- A valid citation must identify a permitted supporting observation for that mechanism. A claim is unsupported if any reference is invalid, repeated, or lacks the necessary joint evidence for acknowledgement.
- Links include non-conflict graph edges and evidence pairs cited together, counted once per case. Incorrect links are those outside the key. B proposed only one link, so its low link error count says little about coverage.
- Abstention counts no returned diagnosis in the six unanswerable cases. Healthy alarms count healthy cases with at least one diagnosis. A failed runner is never recorded as an abstention. One trial per case does not measure variance.

## Reproduction

From the repository root, use the benchmark dependencies and an existing local model. The offline checks rescore the published rows and replay A and D against the recorded proposals. After measurement, the audit adapter gained historical ID recovery, budget counterexamples and short-deadline handling. The normalized benchmark inputs, inference prompts and ranking logic did not change. The full source digest includes the adapter, so keep the published file separate.

```powershell
.\.venv\Scripts\python.exe -m pip install -r benchmarks/requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s benchmarks/watson -v
.\.venv\Scripts\python.exe benchmarks/watson/run.py --local-qwen --out benchmarks/watson/replay.json
.\.venv\Scripts\python.exe benchmarks/watson/browser.py qwen3.5:4b
```

Use `--limit 5` for a shorter initial run. Repeat with the same output path and remove the limit to resume. Completed pairs are saved atomically. A changed model, configuration, case set or WATSON source digest requires a fresh output path. The browser probe uses a temporary database and synthetic inputs. Omit the model argument for deterministic browser checks.

The [5D detection baseline](AI_BASELINE.md) remains a separate experiment. Its automatic confirmed recall was 12.5% and combined confirmed recall was 45%. WATSON did not rerun or revise those measurements.
