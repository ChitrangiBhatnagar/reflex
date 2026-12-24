"""Archivist — persist incident summary + Qdrant memory."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.db.models import Incident
from app.db.session import SessionLocal
from app.events import write_agent_event
from app.memory import upsert_incident_memory
from app.state import ReflexState

logger = logging.getLogger(__name__)


async def archivist(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    diagnosis = state.get("diagnosis") or {}
    verification = state.get("verification_result") or {}
    resolved = bool(verification.get("resolved"))
    status = state.get("status") or ("resolved" if resolved else "escalated")
    outcome = "resolved" if resolved else ("escalated" if status == "escalated" else "failed")

    affected: list[str] = []
    summary = diagnosis.get("summary") or "incident"
    signature = diagnosis.get("root_cause_signature") or "unknown"
    severity = "medium"
    resolved_in_ms = None
    created_at = datetime.now(timezone.utc)

    if incident_id:
        async with SessionLocal() as session:
            inc = await session.get(Incident, UUID(str(incident_id)))
            if inc:
                affected = list(inc.affected_services or [])
                severity = inc.severity
                summary = inc.root_cause_summary or summary
                signature = inc.root_cause_signature or signature
                created_at = inc.created_at or created_at
                if resolved:
                    inc.resolved_at = datetime.now(timezone.utc)
                    if inc.created_at:
                        inc.time_to_resolve_ms = int(
                            (inc.resolved_at - inc.created_at).total_seconds() * 1000
                        )
                        resolved_in_ms = inc.time_to_resolve_ms
                await session.commit()

    action_taken = (state.get("chosen_plan") or [{}])[0].get("action_type", "unknown")
    embedding_text = f"{', '.join(affected)} :: {summary}"
    try:
        memory = upsert_incident_memory(
            incident_id=incident_id or "00000000-0000-0000-0000-000000000000",
            embedding_text=embedding_text,
            root_cause_signature=signature,
            affected_services=affected,
            action_taken=action_taken,
            outcome=outcome,
            severity=severity,
            resolved_in_ms=resolved_in_ms,
            created_at=created_at,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("archivist Qdrant upsert failed for incident %s", incident_id)
        memory = {"error": str(exc), "incident_id": str(incident_id) if incident_id else None}

    await write_agent_event(
        incident_id=incident_id,
        agent_name="archivist",
        step_type="memory_write",
        input_summary={"outcome": outcome},
        output={"memory": memory},
        reasoning="Wrote symptom+root-cause embedding into Qdrant incident_memory and finalized incident fields.",
        confidence=1.0,
        evidence={"collection": "incident_memory"},
    )
    return {"status": status}
