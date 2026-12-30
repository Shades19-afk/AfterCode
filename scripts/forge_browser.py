"""Run the original FORGE browser journey with deterministic provider output."""

import asyncio
import os
import socket
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

import uvicorn

from benchmarks.forge.browser import demo


async def replacement(self, config, prompt, progress):
    await asyncio.sleep(1)
    return '{"before":"count + rate","after":"count * rate"}'


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as tmp,
        socket.socket() as sock,
        patch("aftercode.forge.routes.Adapter.generate", replacement),
    ):
        root = Path(tmp) / "sample"
        root.mkdir()
        os.environ["AFTERCODE_DB"] = str(root.parent / "db")
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("aftercode.api:app", log_level="error"))
        worker = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        worker.start()
        try:
            for _ in range(150):
                if server.started:
                    break
                time.sleep(0.1)
            print(
                "Test double only. The historical harness prints its original model label.",
                flush=True,
            )
            demo(root, f"http://127.0.0.1:{sock.getsockname()[1]}")
        finally:
            server.should_exit = True
            worker.join(timeout=5)
