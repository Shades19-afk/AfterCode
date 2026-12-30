# Install the local preview

Use Python 3.12 and a fresh directory. ZIP users get a prebuilt dashboard. Source users need Node 24 for the production build. This preview is not published.

## Python

Extract the ZIP or open the Milestone 12 checkout. On Windows, Start-AfterCode.cmd creates a private environment, installs core Python packages, builds missing assets if needed and starts the loopback server. Set AFTERCODE_PORT before launch to change ports.

For manual setup on macOS or Linux, from the extracted root run

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m aftercode.product doctor --json

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\activate.bat` in Command Prompt. For source only, run `npm --prefix web ci` then `npm --prefix web run build`. Launch with `python -m aftercode.product serve` and open http://127.0.0.1:8765. The original `python -m aftercode serve` still works at its default port.

Chrome or Playwright Chromium is needed for browser runs. To install the browser explicitly use `python -m playwright install chromium`. Linux may require additional OS libraries. Install requirements-code.txt for indexing and requirements-ai.txt for optional model transports and vault support. No model is included. Configure an existing Ollama service manually in AI Settings. Do not expose the server publicly.

## Local npm archive

The private tarball includes Python sources and the dashboard. It needs Node 24 and an active Python 3.12 environment with the core requirements. Run in a separate tools folder outside the application under test.

    npm install --ignore-scripts --no-audit ./aftercode-local-preview-0.12.0.tgz
    python -m pip install -r node_modules/aftercode-local-preview/requirements.txt
    npm exec --offline -- aftercode doctor --json
    npm exec --offline -- aftercode serve --port 8877

Set AFTERCODE_PYTHON to an absolute interpreter path if needed. In the dashboard, use absolute target paths. The launcher serves from its own package directory.

## VS Code and MCP

Install the local VSIX using **Extensions → Install from VSIX**. Start the server separately. The three AfterCode commands open Overview, Audit Centre and Environment. Match the machine setting `aftercode.port` to your server.

For an MCP stdio client, use an absolute Node executable and replace the paths in this example. Only environment diagnostics and the packaged sample are exposed. No workspace path is accepted.

```json
{"mcpServers":{"aftercode":{"command":"/absolute/path/to/node","args":["/absolute/path/to/node_modules/aftercode-local-preview/distribution/aftercode.cjs","mcp"],"env":{"AFTERCODE_PYTHON":"/absolute/path/to/.venv/bin/python"}}}}
```

## Stop, remove or roll back

Stop active jobs, then use Ctrl+C in the server console. Disconnect any stored credentials before removal. Remove the MCP entry, uninstall the VS Code extension and run `npm uninstall aftercode-local-preview` in the tools folder. The extracted directory and virtual environment can be archived separately. History and media remain under ~/.aftercode or configured overrides. Back them up with the server stopped. Restore an earlier build in another directory with a matching database backup. Never overwrite the only copy or downgrade an active database.
