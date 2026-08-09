"""Embedding provider abstraction (dimensions must match Qdrant collection)."""

from __future__ import annotations

import hashlib
import math
import os
from typing import Literal

EmbeddingProvider = Literal["openai", "local", "deterministic"]

OPENAI_DIM = 1536
LOCAL_DIM = 384


def embedding_provider() -> EmbeddingProvider:
    raw = os.getenv("EMBEDDING_PROVIDER", "deterministic").strip().lower()
    if raw in {"openai", "local", "deterministic"}:
        return raw  # type: ignore[return-value]
    return "deterministic"


def embedding_dim() -> int:
    provider = embedding_provider()
    if provider == "openai":
        return OPENAI_DIM
    if provider == "local":
        return LOCAL_DIM
    # deterministic demo vectors use openai-sized space by default so Memory Map
    # stays compatible when you later flip EMBEDDING_PROVIDER=openai.
    return int(os.getenv("EMBEDDING_DIM", str(OPENAI_DIM)))


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Return embeddings for texts.

    - openai: calls OpenAI embeddings API when OPENAI_API_KEY is set
    - local / deterministic / missing key: stable pseudo-vectors (no network)
    """
    provider = embedding_provider()
    if provider == "openai" and os.getenv("OPENAI_API_KEY"):
        return _embed_openai(texts)
    return [_deterministic_vector(t, embedding_dim()) for t in texts]


def _embed_openai(texts: list[str]) -> list[list[float]]:
    from openai import OpenAI

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    resp = client.embeddings.create(model="text-embedding-3-small", input=texts)
    # API may not preserve order guarantees across all SDKs — sort by index.
    ordered = sorted(resp.data, key=lambda d: d.index)
    return [list(d.embedding) for d in ordered]


def _deterministic_vector(text: str, dim: int) -> list[float]:
    """Hash-based unit vector so seeds are stable across restarts without an API key."""
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    counter = 0
    while len(values) < dim:
        block = hashlib.sha256(digest + counter.to_bytes(4, "big")).digest()
        for i in range(0, len(block), 4):
            if len(values) >= dim:
                break
            n = int.from_bytes(block[i : i + 4], "big") / 0xFFFFFFFF
            values.append(n * 2.0 - 1.0)
        counter += 1
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]
