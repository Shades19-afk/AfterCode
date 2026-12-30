# Local checks
Run from the root after activating the Python environment. Use Node 24 for web changes.

    python -m pip install -r requirements-dev.txt
    python -m unittest discover -s tests -v
    ruff check aftercode tests
    ruff format --check aftercode tests
    mypy aftercode
    npm --prefix web ci
    npm --prefix web run format
    npm --prefix web run build
    npm --prefix web run check

Start the server and inspect the sample. Filter to four issues, refresh, run again and export JSON. Verify keyboard access and narrow screens. Do not commit generated files. Choose a license before public distribution.

## Preview checks

Install benchmarks/requirements.txt for replay tools. Preserve the frozen sources and evidence. Run each suite separately to avoid module-name collisions.

    python -m unittest benchmarks.test_score
    python -m unittest discover -s benchmarks/5d
    python -m unittest discover -s benchmarks/watson
    python -m unittest discover -s benchmarks/retrieval
    python -m unittest discover -s benchmarks/evaluation
    python -m unittest discover -s benchmarks/forge
    python -m aftercode.product doctor --json
    python -m scripts.forge_browser

Use an isolated AFTERCODE_DB, private artifact directory and a loopback server. scripts/acceptance.py and scripts/walkthrough.py take the server origin as their first argument. Only run against an empty disposable workspace. They approve and repeat synthetic browser interactions and update launch screenshots. The FORGE browser check uses a deterministic mock. scripts/layout.py checks widths and axe, with an optional second argument site for a separately served launch directory. Never rerun historical studies into their archived output paths.

On an isolated loopback installation, pass the origin to scripts/preview.py for active capture expiration and scripts/report_load.py for an in-memory 1,000-finding layout test. Both create disposable audits. Use scripts/measure.py paired with two origins for an alternating comparison without changing the archived screenshots.
