"""Persist agent_events and fan out over Redis pub/sub."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import redis.asyncio as redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AgentEvent, Incident
from app.db.session import SessionLocal

EVENTS_CHANNEL = os.getenv("REDIS_EVENTS_CHANNEL", "reflex:events")


def redis_client() -> redis.Redis:
    return redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)


async def publish_event(event_type: str, payload: dict[str, Any]) -> None:
    message = json.dumps({"type": event_type, "payload": payload, "ts": datetime.now(timezone.utc).isoformat()})
    r = redis_client()
    try:
        await r.publish(EVENTS_CHANNEL, message)
    except Exception:  # noqa: BLE001
        # Redis crash is a mesh fault under test; do not fail the incident loop.
        pass
    finally:
        try:
            await r.aclose()
        except Exception:  # noqa: BLE001
            pass


async def set_incident_status(session: AsyncSession, incident_id: str | UUID, status: str) -> None:
    incident = await session.get(Incident, UUID(str(incident_id)))
    if incident:
        incident.status = status
        await session.commit()
        await publish_event(
            "incident_status",
            {"incident_id": str(incident_id), "status": status},
        )


async def write_agent_event(
    *,
    incident_id: str | UUID | None,
    agent_name: str,
    step_type: str,
    output: dict[str, Any],
    reasoning: str,
    confidence: float | None = None,
    evidence: dict[str, Any] | list[Any] | None = None,
    input_summary: dict[str, Any] | None = None,
    session: AsyncSession | None = None,
) -> dict[str, Any]:
    owns_session = session is None
    session = session or SessionLocal()
    try:
        row = AgentEvent(
            incident_id=UUID(str(incident_id)) if incident_id else None,
            agent_name=agent_name,
            step_type=step_type,
            input_summary=input_summary,
            output=output,
            reasoning=reasoning,
            confidence=confidence,
            evidence=evidence,
        )
        session.add(row)
        await session.commit()
        await session.refresh(row)
        payload = {
            "id": str(row.id),
            "incident_id": str(incident_id) if incident_id else None,
            "agent_name": agent_name,
            "step_type": step_type,
            "reasoning": reasoning,
            "confidence": confidence,
            "output": output,
            "evidence": evidence,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        await publish_event("agent_event", payload)
        return payload
    finally:
        if owns_session:
            await session.close()
