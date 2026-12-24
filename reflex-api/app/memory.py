"""Qdrant incident_memory collection helpers."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any
from uuid import UUID

from app.embeddings import embed_texts, embedding_dim

if TYPE_CHECKING:
    from qdrant_client import QdrantClient

COLLECTION = "incident_memory"


def _qdrant_models():
    from qdrant_client.http import models as qm

    return qm


def qdrant_point_id(incident_id: UUID | str) -> str:
    """Qdrant point IDs must be an unsigned integer or UUID string, never a UUID object."""
    return str(UUID(str(incident_id)))


def qdrant_url() -> str:
    return os.getenv("QDRANT_URL", "http://qdrant:6333")


def get_qdrant() -> QdrantClient:
    from qdrant_client import QdrantClient

    return QdrantClient(url=qdrant_url())


def ensure_incident_memory_collection(client: QdrantClient | None = None) -> dict[str, Any]:
    qm = _qdrant_models()
    client = client or get_qdrant()
    dim = embedding_dim()
    names = {c.name for c in client.get_collections().collections}
    if COLLECTION not in names:
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=qm.VectorParams(size=dim, distance=qm.Distance.COSINE),
        )
        return {"created": True, "collection": COLLECTION, "vector_size": dim}

    info = client.get_collection(COLLECTION)
    # qdrant-client versions expose size differently; be defensive.
    existing = None
    try:
        existing = info.config.params.vectors.size  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001
        existing = dim
    return {
        "created": False,
        "collection": COLLECTION,
        "vector_size": existing,
        "expected_vector_size": dim,
    }


def upsert_incident_memory(
    *,
    incident_id: UUID | str,
    embedding_text: str,
    root_cause_signature: str,
    affected_services: list[str],
    action_taken: str,
    outcome: str,
    severity: str,
    resolved_in_ms: int | None,
    created_at: datetime | None = None,
    client: QdrantClient | None = None,
) -> dict[str, Any]:
    qm = _qdrant_models()
    client = client or get_qdrant()
    ensure_incident_memory_collection(client)
    vector = embed_texts([embedding_text])[0]
    created = created_at or datetime.now(timezone.utc)
    point_id = qdrant_point_id(incident_id)
    payload = {
        "incident_id": point_id,
        "embedding_text": embedding_text,
        "root_cause_signature": root_cause_signature,
        "affected_services": affected_services,
        "action_taken": action_taken,
        "outcome": outcome,
        "severity": severity,
        "resolved_in_ms": resolved_in_ms,
        "created_at": created.isoformat(),
    }
    client.upsert(
        collection_name=COLLECTION,
        points=[
            qm.PointStruct(
                id=point_id,
                vector=vector,
                payload=payload,
            )
        ],
    )
    return payload


def search_similar(embedding_text: str, limit: int = 5) -> list[dict[str, Any]]:
    client = get_qdrant()
    ensure_incident_memory_collection(client)
    vector = embed_texts([embedding_text])[0]
    hits = client.search(collection_name=COLLECTION, query_vector=vector, limit=limit)
    return [
        {
            "score": h.score,
            "payload": h.payload,
            "id": str(h.id),
        }
        for h in hits
    ]


def collection_stats() -> dict[str, Any]:
    client = get_qdrant()
    ensure_incident_memory_collection(client)
    info = client.get_collection(COLLECTION)
    return {
        "collection": COLLECTION,
        "points_count": info.points_count,
        "status": str(info.status),
        "vector_size": embedding_dim(),
    }
