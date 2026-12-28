# AfterCode deterministic baseline · 5D v1

The baseline is ready for a controlled comparative experiment. It does not establish production accuracy or justify autonomous action. Milestone 6 has not started. No inference service or cloud credential is used.

## Evidence and reproduction

- [Integrated results](INTEGRATED_EVALUATION.md), [protocol](benchmarks/5d/protocol.md), [environment](benchmarks/5d/results/environment.json), [engine manifest](benchmarks/5d/engines.json), [design manifest](benchmarks/5d/design.json)
- [Applications](benchmarks/5d/apps.py), [reviewed interactions](benchmarks/5d/contracts.py), [independent probes](benchmarks/5d/oracle.py), [assignment verification](benchmarks/5d/results/oracle.json), [scoring](benchmarks/5d/score.py)
- [Cases](benchmarks/5d/results/cases.json), [metrics](benchmarks/5d/results/metrics.json), [observations](benchmarks/5d/results/). File names encode arm, zero-based app index, side and attempt. App order is booking, expenses, inventory and documents. A positive match requires a mapped code from a tested area. Unmapped incidental alerts remain in the observation files.

The 5D v1 key includes 49 LF-normalized files frozen before constructing the apps. The seven design files were locked after the initial independent oracle check and before scoring product behavior. The second oracle run passed 80/80. No detection threshold, case association or contract was revised after observing outcomes.

Windows 11 build 26300, Python 3.12.10, Playwright 1.66.1, Chrome 159.0.8154.113, 16 logical CPUs, 25,439,199,232 bytes RAM. Reuse that configuration for comparability. Exact latencies and browser behavior can differ on other hosts. Run from the repository root in PowerShell with a Python environment, installed Chrome and the benchmark dependencies. SCOUT prefers its Playwright Chromium if installed. The published run used installed Chrome.

    .\.venv\Scripts\python.exe -m pip install -r benchmarks/requirements.txt
    .\.venv\Scripts\python.exe benchmarks/5d/baseline.py verify
    .\.venv\Scripts\python.exe -m unittest discover -s benchmarks/5d -v
    .\.venv\Scripts\python.exe -m unittest benchmarks.test_score -v

The 5D tests reconstruct the published metrics and case rows in temporary storage. For a fresh measurement, first review the synthetic action catalogue, then explicitly approve the fixture run and independent repeat.

    .\.venv\Scripts\python.exe benchmarks/5d/baseline.py run --approve-fixtures --approve-repeat --out benchmarks/5d/replay
    .\.venv\Scripts\python.exe benchmarks/5d/baseline.py score --out benchmarks/5d/replay

Use a new output directory per experiment. Reusing one skips complete block files to resume interrupted work on the same environment. The wrapper protects the published results directory and resolves absolute paths for the frozen scorer. Its original direct invocation with a relative output path failed during loading. Supplying the absolute path scored the same recorded data.

After measurement, the live coordinator gained cooperative cancellation during browser startup to fix a Windows pipe cleanup warning. The [replay wrapper](benchmarks/5d/baseline.py) creates a temporary source tree with the exact [measured coordinator](benchmarks/5d/coordinator-v1.py.txt). The original lock checks all 49 hashes there before running. The working tree stays untouched. Run future versions from separate checkouts and keep this baseline checkout available. Never regenerate manifests to make a changed checkout pass.

## Controls for a future comparison

| Variable | Fixed v1 condition |
| --- | --- |
| Evidence | Rendered loopback app, project metadata, supplied synthetic CI text, same context isolation and supported resources |
| A policy | 90 s per variant, desktop 1366×768 and mobile 390×844. One shared read-only survey, one visual pass, one cold performance sample per profile. No approved actions. |
| B policy | One application-specific reviewed plan per scoped requirement per variant, 30 s per audit. One desktop workflow. No extra actions or retries. |
| Reproduction | One fresh repeat for every block including controls. Score the first pass. Record the second separately. |
| Concurrency | Sequential blocks and browser operations, temporary storage, no persistent test accounts |
| Comparator | Same 40-pair key and observation mapping, full recall denominator, strict and inclusive levels, unknown and skipped counts, identical time and memory accounting |

Compare new methods at the same permissions, budgets and human information level. Report added and lost detections by pair, healthy alarms, unresolved cases, latency and memory. Track whether both sides fail for the same reason. Keep decision thresholds fixed before inspection. Prevent access to fixture source keys, oracle answers, historical misses and case labels when generating plans. Reuse of this published dataset is regression research. A new independently labelled holdout and authorised real application evidence remain necessary for a generalization claim.
