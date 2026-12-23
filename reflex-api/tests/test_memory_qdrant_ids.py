"""Regression coverage for Qdrant point IDs and memory upserts."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID

from qdrant_client.http import models as qm

from app.memory import qdrant_point_id, upsert_incident_memory


class _FakeQdrant:
    def __init__(self) -> None:
        self.upserts: list[dict] = []

    def get_collections(self):
        return SimpleNamespace(collections=[SimpleNamespace(name="incident_memory")])

    def get_collection(self, _name: str):
        return SimpleNamespace(
            config=SimpleNamespace(params=SimpleNamespace(vectors=SimpleNamespace(size=1536))),
            points_count=1,
            status="green",
        )

    def upsert(self, collection_name: str, points: list) -> None:
        self.upserts.append({"collection_name": collection_name, "points": points})


def test_qdrant_point_id_is_uuid_string() -> None:
    incident_id = UUID("11111111-1111-1111-1111-111111111111")
    point_id = qdrant_point_id(incident_id)
    assert point_id == "11111111-1111-1111-1111-111111111111"
    assert isinstance(point_id, str)
    assert qdrant_point_id(str(incident_id)) == point_id


def test_upsert_incident_memory_passes_string_point_id(monkeypatch) -> None:
    fake = _FakeQdrant()
    monkeypatch.setattr("app.memory.embed_texts", lambda _texts: [[0.1] * 1536])
    monkeypatch.setattr("app.memory.embedding_dim", lambda: 1536)

    incident_id = UUID("22222222-2222-2222-2222-222222222222")
    payload = upsert_incident_memory(
        incident_id=incident_id,
        embedding_text="orders timeouts after pool exhaustion",
        root_cause_signature="orders_db_pool_exhaustion",
        affected_services=["orders-svc"],
        action_taken="kill_query",
        outcome="resolved",
        severity="high",
        resolved_in_ms=1200,
        created_at=datetime.now(timezone.utc),
        client=fake,  # type: ignore[arg-type]
    )

    assert payload["incident_id"] == str(incident_id)
    assert len(fake.upserts) == 1
    point = fake.upserts[0]["points"][0]
    assert isinstance(point, qm.PointStruct)
    assert point.id == str(incident_id)
    assert isinstance(point.id, str)
