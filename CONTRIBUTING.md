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
