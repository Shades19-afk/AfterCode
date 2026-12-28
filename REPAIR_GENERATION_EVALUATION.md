# FORGE proposal generation · Milestone 7A

**29 of 32 eligible objectives produced a structurally accepted proposal. Functional repair success was not measured.** No fixture or candidate was executed. The benchmark used the installed local qwen3.5:4b model with Ollama, no external inference and one ATLAS slot.

## Design

[32 new inert cases](benchmarks/forge/cases.py) span four project layouts. Wood has eight Python cases, Fern has eight JavaScript cases, Hive has eight TypeScript cases and Moss has two JSX, two TSX and four CSS cases. They cover the 14 supported repair categories. The developer identified the file and symbol in every case. Four additional controls tested an absent expectation, insufficient regression criteria, a protected test path and a missing saved investigation. They were withheld as clarification, additional evidence, unsupported repair and stale investigation respectively. These are input controls, separate from the 32 defects. All 32 defect requests were eligible. The suite measures developer-requested proposals. Separate tests exercise WATSON admission.

Each request supplied the symptom, developer intent and selected declaration. No solution, test oracle, hidden expected output, labelled line or evaluation rule entered the prompt. Eight TypeScript cases used a direct import. Those cases also ran with only the target declaration, alternating the order of the two conditions. Each condition generated independently. One candidate per request, at most one FORGE regeneration, zero transport retries, 4,096 context, 512 output, temperature zero and a 60-second deadline per attempt. Usage is from live calls. Times include provider preflight and streaming. There were no cache hits or provider failures.

## Results

| Measure | Primary, retrieval enabled | Paired subset with imports | Same subset, target only |
|---|---:|---:|---:|
| Eligible objectives | 32 | 8 | 8 |
| Calls including regeneration | 35 | 8 | 8 |
| Strict structured response | 35/35 | 8/8 | 8/8 |
| Unique applicable block | 33/35 | 8/8 | 8/8 |
| Syntax valid among applicable blocks | 33/33 | 8/8 | 8/8 |
| Retained copies | 29/32 | 8/8 | 8/8 |
| Correct changed file among retained copies | 29/29 | 8/8 | 8/8 |
| Extra line scope flags | 1/29 | 0/8 | 0/8 |
| Objectives regenerated | 3/32 | 0/8 | 0/8 |
| Total inference latency | 61,046 ms | 9,968 ms | 9,889 ms |
| Input / output tokens | 5,165 / 1,002 | 1,322 / 189 | 1,145 / 188 |

The paired retrieval column is part of the primary column. Total unique usage was 43 calls, 6,310 input tokens, 1,190 output tokens and 70,935 ms. Seven of eight paired diff hashes differed. The structural criteria cannot tell which version is better. File accuracy measures containment in a developer-selected file. It says nothing about autonomous localization. Each retained candidate had **Verification unavailable** because these fragments have no associated executable tests.

### Failures and excess scope

- Case 8, empty-bin recovery, triggered the hardcoded-answer guard twice. A legitimate constant fallback may also trigger this guard.
- Case 14, asynchronous submission, failed exact unique matching on both attempts. Neither attempt reached syntax checking.
- Case 15, toggling an open flag, triggered the combined assertion, suppression or unsafe-operation guard twice. The recorded reason does not establish malicious behavior.
- Case 31, search-field sizing, exceeded the designated one-line change scope. The unnecessary-modification proxy flags changes beyond the labelled original line or a replacement longer than one line. One flag in 29 retained proposals is 3.4%. This is a review signal. A multiline edit could be necessary, and a one-line change can still be wrong.

The disposable browser demonstration used a separate TypeScript billing example with a test reference. Qwen proposed multiplication in place of addition for a crate total. The copy entered **Awaiting verification**. An initial browser run stopped on an ambiguous locator after generation. The corrected test passed in two runs, with inference taking 1,047 ms and 11,828 ms respectively. Each call used 157 input and 18 output tokens. The final run included the workspace inventory and current integrity checks. None of these demonstrations contributes to the table.

## Reproduce or resume

From the repository root, install the development and AI dependencies in the Python environment. Use the [FORGE setup](FORGE.md) and a locally installed model. The first three commands are offline. The last command explicitly permits local inference on these fixtures. Reuse your fresh output filename to resume interrupted work. The runner checks model identity, settings, prompt digests, implementation and case inputs before reusing rows. It checkpoints after each objective and refuses to score partial or unmeasured results. Preserve [recorded measurements](benchmarks/forge/results.json).

```powershell
.\.venv\Scripts\python.exe benchmarks/forge/study.py --check
.\.venv\Scripts\python.exe benchmarks/forge/study.py --score benchmarks/forge/results.json
.\.venv\Scripts\python.exe -m unittest discover -s benchmarks/forge -v
.\.venv\Scripts\python.exe benchmarks/forge/study.py --run benchmarks/forge/local-run.json
```

The archived run predates the Windows CRLF correction, tighter integrity and test-reference checks, workspace inventory validation and improved explanation text. The recorded fixtures use LF. Offline checks rebuild all 40 prompt digests and recompute counts from retained metadata. Diff hashes and change ranges are recorded without source or replacements. Replaying patch validation itself requires a fresh generation study. These small hand-authored cases include no production histories, no independently adjudicated fixes and no evidence of application-level reliability.
