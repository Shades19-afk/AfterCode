"""Run with python -m examples.pixel.measure. Labels stay outside the engine."""

import asyncio
import json
import os
import tempfile
import threading
import time
from unittest.mock import patch

import psutil

from aftercode.pixel.engine import Audit, Device, Matrix

from .fixtures import serve

EXPECTED = {
    "movement": "shift:article",
    "forms": "tab:edit aria-required-attr:box aria-valid-attr-value:news button-name:icon color-contrast:hint document-title:page heading-order:chapter html-has-lang:page image-alt:logo label:city link-name:go select-name:area focus:pin",
    "layout": "width:page container:parent clip:ticket truncate:title overlap:back overlay:pay panel:town edge:next",
    "layers": "fixed:top panel:invite fixed:sticky motion:badge",
}


async def measure(origin):
    devices = [Device(width=390, height=844), Device(width=1440, height=900)]
    tp = fp = fn = tn = confirmed = warnings = review = 0
    detail = []
    for group, labels in EXPECTED.items():
        for state in ("ok", "bad"):
            path = f"/{state}/{group}"
            job = Matrix(Audit(url=origin + path, devices=devices, fit=True))
            await job.execute()
            if job.report["status"] != "Complete":
                raise RuntimeError(
                    (
                        path,
                        job.report.get("error"),
                        [v["notes"] for v in job.report["views"]],
                    )
                )
            for v in job.report["views"]:
                target = set(labels.split())
                if group == "layout" and v["device"] == "390x844":
                    target.update(["touch:small", "nav:menu"])
                seen = {
                    i["code"] + ":" + i["locator"].removeprefix("#")
                    for i in v["issues"]
                }
                confirmed += sum(
                    i["classification"] == "Confirmed" for i in v["issues"]
                )
                warnings += sum(i["classification"] == "Warning" for i in v["issues"])
                review += len(v["manual"])
                if state == "ok":
                    tn += len(target - seen)
                    target = set()
                tp += len(target & seen)
                fp += len(seen - target)
                fn += len(target - seen)
                if target != seen:
                    detail.append(
                        [
                            path,
                            v["device"],
                            sorted(target - seen),
                            sorted(seen - target),
                        ]
                    )
            print(path, job.report["duration_ms"], "ms", flush=True)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn),
        "confirmed": confirmed,
        "warnings": warnings,
        "manual_groups": review,
        "differences": detail,
    }


def main():
    with (
        tempfile.TemporaryDirectory() as d,
        patch.dict(os.environ, AFTERCODE_DB=d + "/test.db"),
        serve() as origin,
    ):
        done = threading.Event()
        process = psutil.Process()
        peak = 0

        def sample():
            nonlocal peak
            while not done.wait(0.1):
                rss = 0
                for p in [process, *process.children(recursive=True)]:
                    try:
                        rss += p.memory_info().rss
                    except psutil.Error:
                        pass
                peak = max(peak, rss)

        sampler = threading.Thread(target=sample, daemon=True)
        start = time.monotonic()
        sampler.start()
        try:
            result = asyncio.run(measure(origin))
        finally:
            done.set()
            sampler.join()
        result.update(
            seconds=round(time.monotonic() - start, 2),
            peak_rss_mib=round(peak / 2**20, 1),
        )
        print(json.dumps(result))


if __name__ == "__main__":
    main()
