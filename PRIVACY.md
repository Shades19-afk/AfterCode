# Local data and disclosure

The loopback API maintains SQLite reports, project paths, evidence, usage metadata and optional indexes. The default location is ~/.aftercode/projects.db. AFTERCODE_DB changes the database, and AFTERCODE_ARTIFACTS can relocate browser media. Browser storage holds project selection, theme, guide pointers, review decisions and saved rule settings. These are not encrypted by the dashboard.

Files remain read-only during inspection. Indexing can store identifiers and metadata. FORGE creates separate source-bearing copies only after review. Screenshots, video, trace events, exports, log lines, submitted scenarios and local model prompts may reveal sensitive information. Redaction is heuristic. Use synthetic data, inspect exports, restrict access to the data directory and remove retained media and copies when no longer needed.

Browser checks contact the selected target. A page load may have effects. External inference requires configuration and consent. Depending on the feature, reviewed metadata, symptoms, labels or scoped excerpts may be sent to the configured service. Local providers are separate processes and may log prompts. Check their policies. No analytics are added. Installation can contact package registries. The optional local MCP client receives diagnostics and synthetic sample events only.

Use AI Settings to disconnect credentials before uninstalling. Clear site storage separately from local history. Keep backups private. See [installation](INSTALLATION.md).
