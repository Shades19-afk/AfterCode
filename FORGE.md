# FORGE · Milestone 7A

**Repair Proposals** prepares a local diff for human review. No candidate is verified. No original is edited. Neither test execution nor installation, checkout, deployment or model download is available.

## Start on Windows

Use the [manual setup](README.md#manual-setup) with Python 3.12 and a built dashboard. Install the parser and inference dependencies in the server environment. The server uses an already installed local Ollama model, qwen3.5:4b. The deterministic CLI remains independent of Node, the parsers and model credentials.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-code.txt -r requirements-ai.txt
npm.cmd --prefix web ci
npm.cmd --prefix web run build
.\.venv\Scripts\python.exe -m aftercode serve
```

1. Register an authorized local folder in Projects. Choose **Code Intelligence → Index project**. Use a disposable, non-sensitive project first. Keep the AfterCode database outside project folders.
2. Open **Repair Proposals** and select the project. Enter one relative path with forward slashes, an exact unique symbol and a category. CSS accepts an explicit stylesheet and a simple top-level selector without indexing CSS. Alternatively select a saved WATSON investigation. Its target and diagnosis are fixed.
3. Describe a reproducible failure, the intended behavior and a separate regression check with a pass condition. For a billing error, describe what happens when a second crate is added, how the unit rate should apply and what an empty order should cost. Keep source text, URLs and confidential information out of these fields. The descriptions become local history. FORGE can screen their form but cannot establish that they are truthful, complete or executable.
4. Choose **Review eligibility**. Check the symbol, line interval, SHA-256 revision, evidence, shared excerpts, import names, test references, copy scope and proposed steps. Check each file yourself for sensitive content. The filters are heuristic. Changing the request invalidates the plan.
5. Explicitly approve local model sharing and isolated preparation. **Generate proposal** uses the single ATLAS inference slot. Default settings allow one candidate and one retry. You can request two candidates, disable retries, change context from 2,048 to 4,096 tokens and choose 128 to 1,024 output tokens. Alternatives can be duplicates, which FORGE rejects. Provider failures stop further calls for that objective.
6. In **Candidate history**, open the evidence, original and proposed lines, unified diff, risks, required checks and usage. Select another retained candidate for the same file, symbol and revision to compare. The diff always uses the original snapshot. **Export patch** rechecks the copy, source and saved evidence. A patch contains source including nearby context. Treat the download as private. A later source change requires fresh review.
7. **Reject proposal** records a reason and blocks export. **Delete isolated workspace** deletes the working files, original target snapshot and replacement record. Rejection alone preserves the copy for comparison. Deletion keeps metadata, including the reviewed descriptions and prior hashes. There are at most 32 retained copies across projects and 200 inactive history entries. Remove old copies before reaching capacity. Exported downloads have separate lifetimes.

## Decisions and boundaries

- **Eligible for proposal** authorizes nothing by itself. A developer request needs a named location, symptom, distinct expectation and separate check. It is a developer report without independent reproduction. A saved investigation additionally requires a matching completed project audit, one retained diagnosis at likely or stronger confidence, a unique live supported citation, confirmed failed evidence and no unresolved feedback, ambiguity, contradictions or competing explanations. Only the standing lack of independent verification may remain in the WATSON withholding list. There is no fallback from a rejected handoff to a developer request.
- **Requires developer clarification** covers incomplete objectives and ambiguous locations. **Requires additional evidence** covers weak diagnoses, conflicts and missing regression criteria. **Unsupported repair** covers protected scopes, unavailable parsers and unsafe or oversized requests. **Stale investigation** requires a refreshed index or investigation. Every plan and proposal remains **Ineligible for automatic repair**.
- **Generated** means replacement data was returned. **Structurally valid** means the bounded edit parsed and passed local checks. **Rejected** can reflect a failed attempt, unsafe scope, duplicate, provider error or human decision. **Awaiting verification** indicates associated test references were located. **Verification unavailable** indicates no associated test was located or the copy was removed. No state establishes behavioral correctness.

## Scope and data flow

Supported categories include calculations, filtering, ordering, asynchronous sequencing, component props, persistence, loading, transformations, events, validation, layout, API mapping, recovery and binding. Work is limited to one application declaration in Python, JavaScript, TypeScript, JSX, TSX or CSS. Complex declarations, overloads, nested styles, protected code, configuration, dependencies, credentials, generated files and deployment changes can be refused. Syntax comes from the existing Python AST and Tree-sitter parsers plus the CSS grammar. There is no type or runtime verification.

The local request contains the category, reported behavior and intent, selected path, symbol and declaration, and confirmed evidence IDs where applicable. Optional retrieval adds import names, test paths and bounded excerpts from directly related files. No test bodies or regression instructions are requested as model context. Budgeting conservatively estimates input from UTF-8 bytes and reserves room for output, framing and retry hints. The model receives untrusted data with no tools. Output is a strict pair of exact before and after strings. FORGE finds a single matching location, constructs the diff and checks the symbol again. Limits include a 30-line, 2,400-character original declaration, 24 changed lines and an 8 KiB diff. The local-only provider uses temperature zero, thinking off and a 60-second timeout per attempt. Actual returned token counters are recorded when available.

The project supplies current working bytes, including uncommitted edits. SHA-256 content revisions define the baseline for both Git and ordinary folders. No Git operation is needed for copying. Up to five files with a combined original size of 512 KiB are admitted, each at most 256 KiB. Only the target, nearby dependencies and associated checks are copied. The source index does not store replacements. A private folder named `.aftercode-forge-<database tag>/<candidate ID>` beside the database holds the original target, replacement JSON and a sparse `work` directory. SQLite stores history and hashes. Cleanup visits known paths only and refuses unsafe links. An interrupted process or unknown files can require manual inspection of this folder. Protect the local account and data directory. **File isolation provides no secure execution sandbox.** Never run an unfamiliar candidate based on structural checks alone.

The [typed JUDGE input](aftercode/forge/models.py) names the workspace and original and proposed file hashes. It records failure details, evidence, test references, mandatory regression comparisons, acceptance criteria and integrity results. Execution permission and verification are fixed to false. A future independent reviewer must recheck all inputs, reproduce the baseline, use unchanged tests and a healthy control, and assess regressions under separately authorized isolation.

## Validation

See [repair generation measurements](REPAIR_GENERATION_EVALUATION.md). For the disposable browser demo, build the dashboard, ensure the model is already installed, and explicitly opt in with `.\.venv\Scripts\python.exe benchmarks/forge/browser.py --local-qwen`. Only the temporary fixture is shared. The demo checks the proposal workflow and never runs the generated code.
