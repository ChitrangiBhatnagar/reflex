"""Tier-2 approval grace period — auto-resume interrupted graphs after a timeout."""

from __future__ import annotations

import asyncio
import os
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import redis.asyncio as redis

from app.db.models import Incident
from app.db.session import SessionLocal

_pending: dict[str, asyncio.Task[None]] = {}
GRACE_KEY_PREFIX = "reflex:grace:"


def _redis() -> redis.Redis:
    return redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)


def tier2_grace_seconds() -> int:
    return max(5, int(os.getenv("TIER2_GRACE_SECONDS", "60")))


async def set_grace_deadline(incident_id: str, seconds: int | None = None) -> str:
    seconds = seconds or tier2_grace_seconds()
    deadline = datetime.now(timezone.utc) + timedelta(seconds=seconds)
    iso = deadline.isoformat()
    r = _redis()
    try:
        await r.setex(f"{GRACE_KEY_PREFIX}{incident_id}", seconds + 120, iso)
    finally:
        await r.aclose()
    return iso


async def get_grace_deadline(incident_id: str) -> str | None:
    r = _redis()
    try:
        return await r.get(f"{GRACE_KEY_PREFIX}{incident_id}")
    finally:
        await r.aclose()


async def clear_grace_deadline(incident_id: str) -> None:
    r = _redis()
    try:
        await r.delete(f"{GRACE_KEY_PREFIX}{incident_id}")
    finally:
        await r.aclose()


def cancel_grace(incident_id: str) -> None:
    task = _pending.pop(str(incident_id), None)
    if task and not task.done():
        task.cancel()


def schedule_tier2_grace(incident_id: str, seconds: int | None = None) -> None:
    """Auto-approve Tier-2-only plans if still awaiting approval after grace."""
    incident_id = str(incident_id)
    cancel_grace(incident_id)
    seconds = seconds or tier2_grace_seconds()

    async def _run() -> None:
        try:
            await asyncio.sleep(seconds)
            async with SessionLocal() as session:
                incident = await session.get(Incident, UUID(incident_id))
                if not incident or incident.status != "awaiting_approval":
                    return
            from app.runner import resume_incident_graph

            await resume_incident_graph(incident_id, "approved", via="grace_period")
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            return
        finally:
            _pending.pop(incident_id, None)
            await clear_grace_deadline(incident_id)

    _pending[incident_id] = asyncio.create_task(_run())


async def grace_meta_for_incident(incident_id: str) -> dict[str, Any] | None:
    deadline = await get_grace_deadline(incident_id)
    if not deadline:
        return None
    try:
        ends = datetime.fromisoformat(deadline)
        if ends.tzinfo is None:
            ends = ends.replace(tzinfo=timezone.utc)
        remaining = max(0, int((ends - datetime.now(timezone.utc)).total_seconds()))
    except ValueError:
        remaining = 0
    return {
        "grace_deadline": deadline,
        "grace_seconds_remaining": remaining,
        "tier2_grace_seconds": tier2_grace_seconds(),
    }
