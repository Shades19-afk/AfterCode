"""Reviewed local benchmark. The labels and expectations here never enter the planner."""

import asyncio
import json
import os
import tempfile
import threading
from pathlib import Path
from time import monotonic
from typing import get_args

from aftercode.tesla.planner import Approval, Profile
from aftercode.tesla.runtime import Campaign, Selection, Settings
from examples.scout.server import Demo, ThreadingHTTPServer
from examples.tesla.holdout import ReadingList
from examples.tesla.server import Desk


async def measure(handler, mode, exports):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/{mode}/"
        x = Campaign(
            Settings(
                url=url,
                profiles=list(get_args(Profile)),
                max_pages=2,
                budget_s=300,
                max_interactions=200,
                timeout_ms=1700,
            )
        )
        await x.execute()
        if not x.pages:
            raise RuntimeError(x.notice)
        generated = [c for c in x.cases if c.scenario.url == url]
        result = {
            "fixture": handler.__name__,
            "mode": mode,
            "discovery_ms": x.elapsed,
            "pages": len(x.pages),
            "ready": sum(not c.review for c in generated),
            "needs_review": sum(c.review for c in generated),
            "baseline": x.baselines[0]["issues"],
            "trials": [],
        }
        chosen = []
        for c in generated:
            k = c.kind
            first = c.scenario.steps[0].target
            expected = ""
            if handler == Demo:
                if (
                    k not in {"observe", "submit", "toggle", "upload", "filter_reset"}
                    or first == "Open notebook"
                ):
                    continue
                if k == "submit":
                    expected = "Profile saved"
            elif handler == Desk:
                if k in {"observe", "activation", "refresh_loading"} or (
                    k == "repeat" and first != "Stamp"
                ):
                    continue
                expected = {
                    "search": "Sample parcel",
                    "empty_search": "No results",
                    "repeat": "1 stamped",
                    "recovery": "Available",
                }.get(k, "")
            a = Approval(
                id=c.id,
                expected=expected,
                disposable=True,
                persist=k == "submit",
                repeat=k == "submit" and mode == "broken",
            )
            chosen.append(a)
            if mode == "fixed" and exports:
                from aftercode.tesla.export import typescript

                (exports / f"{handler.__name__}-{c.id}.spec.ts").write_text(
                    typescript(x.resolve(a)), encoding="utf8"
                )
        x.prepare(Selection(approved=chosen))
        await x.execute()

        def record(c):
            item = x.results[c.id]
            return [
                c.kind,
                c.profile,
                c.source,
                item["classification"],
                [a["status"] for a in item["attempts"]],
                sum(a["duration"] for a in item["attempts"]),
            ]

        result["trials"] = [record(c) for c, a in x.selected]
        if handler == Demo:
            observe = next(
                c
                for c in generated
                if c.kind == "observe" and c.scenario.steps[0].target == "Add note"
            )
            x.prepare(
                Selection(
                    approved=[
                        Approval(
                            id=observe.id,
                            expected="1 note",
                            disposable=True,
                            repeat=mode == "broken",
                        )
                    ]
                )
            )
            await x.execute()
            result["trials"].append(record(x.selected[0][0]))
        server.shutdown()
        return result


async def main():
    start = monotonic()
    output = []
    exports = (
        Path(os.environ["TESLA_EXPORT_DIR"])
        if "TESLA_EXPORT_DIR" in os.environ
        else None
    )
    with tempfile.TemporaryDirectory() as folder:
        os.environ.update(
            AFTERCODE_DB=folder + "/tests.db", AFTERCODE_ARTIFACTS=folder + "/artifacts"
        )
        for handler, mode in [
            (Demo, "broken"),
            (Demo, "fixed"),
            (Desk, "broken"),
            (Desk, "fixed"),
            (ReadingList, "heldout"),
        ]:
            r = await measure(handler, mode, exports)
            print(
                handler.__name__,
                mode,
                len(r["trials"]),
                [t[:4] for t in r["trials"] if t[3] != "verified"],
                flush=True,
            )
            output.append(r)
    print("Total", round(monotonic() - start, 1))
    Path("tesla-results.json").write_text(
        json.dumps(
            {"seconds": round(monotonic() - start, 1), "runs": output}, indent=2
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    asyncio.run(main())
