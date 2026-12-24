"""Approval timeouts survive API restarts (reschedule or reject expired)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.db.models import Incident
from app.grace import recover_awaiting_approval_timeouts
from evals.fakes import MemoryStore, session_factory


@pytest.mark.asyncio
async def test_startup_recovery_rejects_expired_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.grace as grace_mod

    store = MemoryStore()
    factory = session_factory(store)
    incident_id = uuid4()
    store.add_incident(
        Incident(
            id=incident_id,
            status="awaiting_approval",
            severity="high",
            affected_services=["catalog-svc"],
            created_at=datetime.now(timezone.utc),
        )
    )

    monkeypatch.setattr(grace_mod, "SessionLocal", factory)
    expired = (datetime.now(timezone.utc) - timedelta(seconds=30)).isoformat()
    resumes: list[tuple[str, str | None]] = []

    async def _fake_get_deadline(_iid: str) -> str:
        return expired

    async def _fake_resume(iid: str, decision: str, *, via: str | None = None) -> dict:
        resumes.append((decision, via))
        return {"incident_id": iid}

    monkeypatch.setattr(grace_mod, "get_approval_deadline", _fake_get_deadline)
    monkeypatch.setattr("app.runner.resume_incident_graph", _fake_resume)
    async def _noop_clear(*_args) -> None:
        return None

    monkeypatch.setattr(grace_mod, "clear_approval_deadline", _noop_clear)

    await recover_awaiting_approval_timeouts()

    assert resumes == [("rejected", "approval_timeout")]


@pytest.mark.asyncio
async def test_startup_recovery_reschedules_active_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.grace as grace_mod

    store = MemoryStore()
    factory = session_factory(store)
    incident_id = uuid4()
    store.add_incident(
        Incident(
            id=incident_id,
            status="awaiting_approval",
            severity="high",
            affected_services=["catalog-svc"],
            created_at=datetime.now(timezone.utc),
        )
    )

    monkeypatch.setattr(grace_mod, "SessionLocal", factory)
    future = (datetime.now(timezone.utc) + timedelta(seconds=600)).isoformat()
    scheduled: list[int] = []

    async def _fake_get_deadline(_iid: str) -> str:
        return future

    def _capture_schedule(_iid: str, seconds: int | None = None) -> None:
        scheduled.append(int(seconds or 0))

    monkeypatch.setattr(grace_mod, "get_approval_deadline", _fake_get_deadline)
    monkeypatch.setattr(grace_mod, "schedule_tier2_approval_timeout", _capture_schedule)
    async def _should_not_resume(*_args, **_kwargs) -> dict:
        raise AssertionError("should not resume active approval")

    monkeypatch.setattr("app.runner.resume_incident_graph", _should_not_resume)

    await recover_awaiting_approval_timeouts()

    assert len(scheduled) == 1
    assert 500 < scheduled[0] <= 600
