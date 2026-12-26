"""Execute generated TypeScript with @playwright/test and disposable servers."""

import asyncio
import json
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import get_args

from aftercode.tesla.export import typescript
from aftercode.tesla.planner import Approval, Profile
from aftercode.tesla.runtime import Campaign, Settings
from examples.scout.server import Demo, ThreadingHTTPServer
from examples.tesla.server import Desk


async def check(handler, folder: Path):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        plan = Campaign(
            Settings(url=url + "/fixed/", profiles=list(get_args(Profile)), max_pages=1)
        )
        await plan.execute()
        assert plan.cases, plan.notice
        directory = folder / handler.__name__
        directory.mkdir()
        total = 0
        for c in plan.cases:
            first = c.scenario.steps[0].target
            if (
                c.kind == "repeat"
                and first != "Stamp"
                or c.kind in ("repeat_submit", "activation", "observe")
                and first == "Retry stock"
            ):
                continue
            expected = {
                "search": "Sample parcel",
                "empty_search": "No results",
                "repeat": "1 stamped",
                "submit": "Profile saved",
                "recovery": "Available",
            }.get(c.kind, "")
            if c.review and not expected:
                continue
            case = plan.resolve(
                Approval(id=c.id, expected=expected, persist=c.kind == "submit")
            )
            (directory / f"{c.id}.spec.ts").write_text(
                typescript(case), encoding="utf8"
            )
            total += 1
        config = directory / "playwright.config.cjs"
        config.write_text(
            "module.exports="
            + json.dumps(
                {
                    "workers": 1,
                    "retries": 0,
                    "use": {"channel": "chrome"},
                    "outputDir": str(directory / "out"),
                }
            ),
            encoding="utf8",
        )
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if not npm:
            raise RuntimeError("Install Node and npm first")
        await asyncio.to_thread(
            subprocess.run,
            [
                npm,
                "exec",
                "--offline",
                "--",
                "playwright",
                "test",
                "--config",
                str(config),
                "--reporter=dot",
            ],
            cwd="web",
            env={**os.environ, "AFTERCODE_DISPOSABLE": "1", "AFTERCODE_BASE_URL": url},
            check=True,
            timeout=180,
        )
        print(handler.__name__, total, flush=True)
        server.shutdown()


async def main():
    with tempfile.TemporaryDirectory(dir=Path("web").resolve()) as folder:
        os.environ.update(
            AFTERCODE_DB=folder + "/db", AFTERCODE_ARTIFACTS=folder + "/media"
        )
        for handler in (Demo, Desk):
            await check(handler, Path(folder))


if __name__ == "__main__":
    asyncio.run(main())
