"""Optional local reranking. Embeddings are ephemeral and share ATLAS's slot."""

import asyncio
import math

from ..atlas.contracts import Connection
from ..atlas.provider import HTTPProvider, Unavailable, slot


async def similarities(model: str, query: str, items: list[dict]) -> dict[str, float]:
    async with asyncio.timeout(25), slot():
        client = HTTPProvider(Connection())
        try:
            if (
                model not in await client.models()
                or not 0 < client.sizes[model] <= 4096 * 1048576
            ):
                raise Unavailable("No matching local model")
            meta = await client.data("/show", {"model": model})
            if (
                meta.get("remote_host")
                or meta.get("remote_model")
                or "embedding" not in meta.get("capabilities", [])
            ):
                raise Unavailable("No embedding capability")
            response = await client.data(
                "/embed",
                {
                    "model": model,
                    "input": [query[:320], *[item["text"][:420] for item in items]],
                    "truncate": False,
                    "options": {"num_ctx": 4096},
                },
            )
            first, *others = response["embeddings"]

            def cosine(a, b):
                value = sum(x * y for x, y in zip(a, b, strict=True)) / (
                    math.hypot(*a) * math.hypot(*b)
                )
                if not math.isfinite(value):
                    raise ValueError
                return value

            return {
                item["id"]: cosine(first, v)
                for item, v in zip(items, others, strict=True)
            }
        finally:
            await client.close()
