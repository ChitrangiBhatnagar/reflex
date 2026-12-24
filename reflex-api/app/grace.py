"""Tier-2/3 approval timeout — reject when expired; never auto-approve."""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.background import spawn_background
from app.events import redis_client
from sqlalchemy import select

from app.db.models import Incident
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)

_pending: dict[str, asyncio.Task[None]] = {}
DEADLINE_KEY_PREFIX = "reflex:approval_deadline:"


def tier2_approval_timeout_seconds() -> int:
    return max(60, int(os.getenv("TIER2_APPROVAL_TIMEOUT_SECONDS", "3600")))


async def set_approval_deadline(incident_id: str, seconds: int | None = None) -> str:
    seconds = seconds or tier2_approval_timeout_seconds()
    deadline = datetime.now(timezone.utc) + timedelta(seconds=seconds)
    iso = deadline.isoformat()
    r = redis_client()
    try:
        await r.setex(f"{DEADLINE_KEY_PREFIX}{incident_id}", seconds + 120, iso)
    finally:
        await r.aclose()
    return iso


async def get_approval_deadline(incident_id: str) -> str | None:
    r = redis_client()
    try:
        return await r.get(f"{DEADLINE_KEY_PREFIX}{incident_id}")
    finally:
        await r.aclose()


async def clear_approval_deadline(incident_id: str) -> None:
    r = redis_client()
    try:
        await r.delete(f"{DEADLINE_KEY_PREFIX}{incident_id}")
    finally:
        await r.aclose()


def cancel_approval_timeout(incident_id: str) -> None:
    task = _pending.pop(str(incident_id), None)
    if task and not task.done():
        task.cancel()


def schedule_tier2_approval_timeout(incident_id: str, seconds: int | None = None) -> None:
    """If still awaiting approval after the timeout, resume with rejection (never auto-approve)."""
    incident_id = str(incident_id)
    cancel_approval_timeout(incident_id)
    seconds = seconds or tier2_approval_timeout_seconds()

    async def _run() -> None:
        try:
            await asyncio.sleep(seconds)
            async with SessionLocal() as session:
                incident = await session.get(Incident, UUID(incident_id))
                if not incident or incident.status != "awaiting_approval":
                    return
            from app.runner import resume_incident_graph

            await resume_incident_graph(incident_id, "rejected", via="approval_timeout")
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("approval timeout task failed for incident %s", incident_id)
        finally:
            _pending.pop(incident_id, None)
            await clear_approval_deadline(incident_id)

    task = spawn_background(_run(), name=f"approval-timeout:{incident_id}")
    _pending[incident_id] = task


async def approval_deadline_meta(incident_id: str) -> dict[str, Any] | None:
    deadline = await get_approval_deadline(incident_id)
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
        "approval_deadline": deadline,
        "approval_seconds_remaining": remaining,
        "tier2_approval_timeout_seconds": tier2_approval_timeout_seconds(),
    }


# Compatibility aliases (older imports)
tier2_grace_seconds = tier2_approval_timeout_seconds
set_grace_deadline = set_approval_deadline
get_grace_deadline = get_approval_deadline
clear_grace_deadline = clear_approval_deadline
cancel_grace = cancel_approval_timeout
grace_meta_for_incident = approval_deadline_meta
schedule_tier2_grace = schedule_tier2_approval_timeout


async def recover_awaiting_approval_timeouts() -> None:
    """On API startup, reject expired approvals or reschedule in-process timers."""
    from app.runner import resume_incident_graph

    async with SessionLocal() as session:
        rows = (
            await session.execute(select(Incident).where(Incident.status == "awaiting_approval"))
        ).scalars().all()

    now = datetime.now(timezone.utc)
    for incident in rows:
        incident_id = str(incident.id)
        deadline_str = await get_approval_deadline(incident_id)
        remaining: int | None = None
        if deadline_str:
            try:
                ends = datetime.fromisoformat(deadline_str)
                if ends.tzinfo is None:
                    ends = ends.replace(tzinfo=timezone.utc)
                remaining = int((ends - now).total_seconds())
            except ValueError:
                remaining = -1

        if remaining is not None and remaining <= 0:
            logger.info("approval deadline expired for %s; rejecting on startup", incident_id)
            await resume_incident_graph(incident_id, "rejected", via="approval_timeout")
            await clear_approval_deadline(incident_id)
            continue

        seconds = remaining if remaining is not None and remaining > 0 else tier2_approval_timeout_seconds()
        if remaining is None:
            await set_approval_deadline(incident_id, seconds)
        schedule_tier2_approval_timeout(incident_id, seconds)
        logger.info("rescheduled approval timeout for %s in %ss", incident_id, seconds)
