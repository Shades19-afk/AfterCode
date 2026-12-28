# Code Intelligence · Milestone 6C

Code Intelligence builds a local index for a project you register and explicitly select. You can search it, explore dependencies and let WATSON retrieve source evidence for findings from that same project. No indexing starts when you register, scan, run an ordinary audit or open an unindexed project.

## Start on Windows

From a source checkout, follow the [README](README.md#manual-setup) for Python 3.12 and the dashboard. Install the local parser extensions in the same environment that runs the server. The development requirements already include them. The optional AI transport is needed only for model requests.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-code.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
npm.cmd --prefix web ci
npm.cmd --prefix web run build
.\.venv\Scripts\python.exe -m aftercode serve
```

Skip the npm commands if the static dashboard is already built. The CLI and core server continue to work without Node, parser extensions, cloud credentials or installed models.

1. Open http://127.0.0.1:8765. In **Projects**, register a local folder you are authorized to inspect. Use a disposable fixture when testing.
2. Open **Code Intelligence**, choose the registered project and press **Index project**. Indexing never runs an application, package script or build. Keep an eye on excluded files and parse errors when interpreting results.
3. Search by symbol, path, a stack location such as `src/view.tsx:42`, or a short description. Switch between lexical and hybrid ranking. The numbers beside results are ranking scores, not confidence percentages. Review the reason labels, live excerpt, symbol bounds and revision.
4. Select a graph node to refocus on that symbol or module. Solid edges show resolved import or export syntax. Dashed edges indicate an inferred call or component reference. Impact depth ranges from zero to three. A dependency is a possible route for an effect. It does not prove that a particular path ran.
5. Review **Git activity** for indexed files changed relative to HEAD, including newly added paths, and recent local history. Select a file to search for its current symbols. Refresh the index to update the Git snapshot after a commit.
6. After editing files outside AfterCode, use **Check status** and **Update index**. **Rebuild** reparses all eligible files. **Delete index** deletes the local index and Git summary after confirmation. It leaves the project and historical investigation records untouched.

## Use in WATSON

In **Audit Centre**, choose the same registered project. An anonymous directory does not authorize source retrieval. To run automatically, choose **Mission Control**, enable WATSON after the audit, then check **Retrieve evidence from this project's local index**. For historical or selected findings, open a finished registered audit and enable this option in WATSON. You can supply a short symptom or stack location and choose 1–10 matches. The text is transient. Keep credentials and confidential values out of it.

- **Quick** retrieves locally. **Standard** and **Deep** can request a bounded ranking from a model. A specific deterministic diagnosis, contradictory observations, missing matches or missing permission can prevent a model call. WATSON retains the local ranking, records disagreements and presents reviewed source hypotheses separately.
- To use an installed Ollama model, choose **Use AI for WATSON**, check the model and approve both observation sharing and source sharing. The local service defaults to `127.0.0.1:11434`. For an [explicitly configured compatible endpoint](ATLAS.md#optional-inference), external access and external source transmission require separate approvals. Ordinary evidence sharing alone cannot enable either.
- Source-enabled inference sends the additional symptom, bounded observation labels and selected excerpts with relative paths, symbols and line numbers. Treat even local inference as data sharing. Filtered files can still contain sensitive data. Use only projects and endpoints approved for this purpose.
- An excerpt button is bound to an evidence ID, registered project, chunk ID, file, symbol, line interval and SHA-256 file revision. Reopening a result verifies those links against the current local source. A stale link needs a refreshed index and a new investigation. The current working tree may differ from the version deployed when an older incident happened.
- Model output is restricted to a short list of mechanism labels and numeric references. No free-form code, paths, tool calls, patches or instructions are accepted. Local checks reject unknown references and incompatible syntax. Explanations and verification prompts are local wording. Matching syntax cannot prove a root cause.

## Retrieval and storage

[FORGE](FORGE.md) reuses the registered project, structural index and direct relationships for a separately approved proposal. The index itself never initiates generation. A proposed edit and its sparse source copy have their own retention controls. Deleting the index does not remove these copies.

Python uses the standard AST. JavaScript, JSX, TypeScript and TSX use pinned Tree-sitter grammars. Each named definition, method, class, component, recognized route and remaining module section receives a structural range. The chunk ID incorporates path, parent, name, kind and occurrence order. A line insertion usually preserves it. Renames, moves or changes to duplicate declaration order can change it.

The existing local SQLite database stores per-file metadata, hashes, symbol relationships, route strings and bounded hashed term frequencies. It does not store code bodies in these tables. Updates compare file hashes and replace changed rows atomically. Ignored, invalid or removed files leave the active set on a successful update. Search builds an in-memory inverted index over this metadata. No separate vector database is required. Names, paths, routes and hashed terms are sensitive local metadata. Hashing does not provide anonymity.

Hybrid scoring combines BM25 term matches with exact symbols, file and stack locations, route and component identities, graph proximity and small Git bonuses for already relevant results. Ranked matches are deduplicated. The API exposes top-k, structural weight, depth and Git weight. The explorer can optionally rerank up to 12 candidates by cosine similarity. Enter a compatible installed **embedding** model and check the single-search local permission. A capability check precedes the embedding request. No remote embeddings, automatic downloads or persistent vectors are used. If unavailable, the search falls back to lexical and structural ranking.

Git inspection uses bounded local history and object reads without running checkout, filters, external diffs or project hooks. It works on ordinary root checkouts. Linked worktrees, alternate object stores, very large metadata trees and some configurations are unsupported. Recent history covers the last eight commits and current eligible paths. Changed function comparison is bounded to the first 32 changed paths. Deleted definitions have no current source link. File history and recency provide context only.

## Investigation ranking · 6D

WATSON can compare lexical, structural, hybrid and reciprocal rank fusion strategies. Adaptive retrieval gives lexical matches priority unless it has a unique exact symbol or needs structural fallback. It may trim an especially concentrated shortlist. A retrieved range and an accepted explanation are evaluated separately. The [new study](AI_EVALUATION.md) includes ranking ablations and claim-level results. Existing explorer permissions and original benchmark inputs are preserved.

## Operational limits

- One background index worker, four queued or running project jobs combined. Up to 2,000 candidate source files, 24 MiB admitted source, 256 KiB per file, 16,000 chunks and 400 symbols per file. A failed rebuild leaves the prior snapshot available. Review status before using it. Search and status recheck live files, so large trees can add latency even when parsing is skipped.
- Local ignore files include nested `.gitignore`, `.ignore` and `.aftercodeignore`. Directory exclusions are conservative. Hidden paths, dependencies, build outputs, caches, nested repositories, symlinks, junctions, hard-linked files, unsupported encodings, binary data, suspicious credentials and generated-file patterns are excluded. Secret detection is heuristic. Exclude sensitive directories explicitly.
- The explorer shows up to 32 graph nodes and 64 edges. Excerpts display at most 12,000 characters. Retrieval uses bounded lexical summaries and structural resolution. Dynamic imports, re-exports, path aliases, overloads, decorators, framework conventions and runtime dispatch can leave incomplete or ambiguous edges.
- Default model settings use one shared ATLAS slot, temperature zero, a 4,096-token context and 512 output tokens. The prompt builder reserves response space, estimates input conservatively in UTF-8 bytes, considers at most 12 observations and trims excerpts to at most 720 characters each. Some matches can appear in the dashboard without fitting the prompt. A local, optional five-minute cache stores up to 16 structured rankings keyed by model settings, evidence and source revisions. Provider usage is recorded when available.
- No deployment, code execution, source changes, patch generation or training. See [retrieval evaluation](RETRIEVAL_EVALUATION.md) for measured performance, scoring and known weaknesses.
