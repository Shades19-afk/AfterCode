"""Opt-in real local verification with synthetic evidence. No model installation."""

import asyncio
import os
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def exercise():
    from aftercode.atlas.contracts import Inference, InvestigationRequest
    from aftercode.audit import evidence as ev
    from aftercode.models import config, ledger, routes
    from aftercode.models import operations as ai
    from aftercode.models.hardware import hardware
    from aftercode.watson.engine import investigate

    p = config.Profile(provider="ollama", model="qwen3.5:4b", cache=True)
    item = next(
        x for x in await routes.discover(p.provider, False) if x["model"] == p.model
    )
    print(item, hardware())
    config.save(config.Settings(profiles=[p], default=p.id))
    area = ev.area("Orbit")
    ev.finish(area)
    ev.add(area, "runtime.version", "Runtime", "Install", location="log line 4")
    fixture = {
        "id": uuid4().hex,
        "project": 7,
        "started": "2026-01-01T00:00:00Z",
        "areas": [area],
    }
    for cached in [False, True]:
        choice = routes.choose("watson")
        options = InvestigationRequest(
            mode="standard", inference=Inference(model=choice["handle"], share=True)
        )
        provider = ai.investigator(options)
        result = await investigate(fixture, options, provider)
        ai.attribute(result, provider)
        row = ledger.dashboard()["rows"][0]
        print(
            row["status"],
            row["input_tokens"],
            row["output_tokens"],
            row["latency_ms"],
            result.usage.fallback,
        )
        assert result.usage.cached == cached
        assert row["status"] == ("cached" if cached else "ok")
        if not cached:
            assert row["input_tokens"] and row["output_tokens"]
    if "--vault" in sys.argv:
        value = uuid4().hex
        assert config.vault()
        try:
            config.connect(
                config.Credential(provider="openai", storage="system", key=value)
            )
            record = config.connections()["openai"]
            assert config.secret(record) == value
        finally:
            config.disconnect("openai")
        assert (
            config.vault().get_password(
                config.vault_service(record["account"]), record["account"]
            )
            is None
        )
        print("Synthetic system credential round trip and removal passed")


if __name__ == "__main__":
    if "--local-qwen" not in sys.argv:
        raise SystemExit("Opt in with --local-qwen [--vault]")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["AFTERCODE_DB"] = str(Path(tmp) / "demo.db")
        os.environ["AFTERCODE_ARTIFACTS"] = str(Path(tmp) / "artifacts")
        asyncio.run(exercise())
