"""Embedding backend: real OpenAI-compatible embeddings when a key is
configured, otherwise a deterministic hash-based pseudo-embedding so pgvector
search still works (cosine similarity over a stable projection) offline."""
from __future__ import annotations

import hashlib
import math

from app.config import get_settings


def _hash_embedding(text: str, dim: int) -> list[float]:
    vector: list[float] = []
    seed = text.encode("utf-8")
    counter = 0
    while len(vector) < dim:
        digest = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
        for i in range(0, len(digest), 4):
            if len(vector) >= dim:
                break
            chunk = digest[i : i + 4]
            value = int.from_bytes(chunk, "big") / 2**32  # [0, 1)
            vector.append(value * 2 - 1)  # [-1, 1)
        counter += 1
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norm for v in vector]


async def embed_texts(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    if settings.mock_llm or not settings.openai_api_key or settings.openai_api_key.startswith("sk-your"):
        return [_hash_embedding(t, settings.embedding_dim) for t in texts]

    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
    response = await client.embeddings.create(model=settings.embedding_model, input=texts)
    return [item.embedding for item in response.data]


async def embed_text(text: str) -> list[float]:
    return (await embed_texts([text]))[0]
