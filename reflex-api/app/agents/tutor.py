"""Tutor — update action_effectiveness from verified outcomes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.db.models import ActionEffectiveness, Incident
from app.db.session import SessionLocal
from app.events import write_agent_event
from app.state import ReflexState


async def tutor(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    diagnosis = state.get("diagnosis") or {}
    verification = state.get("verification_result") or {}
    resolved = bool(verification.get("resolved"))
    approval = state.get("approval_status")
    executed = [
        r
        for r in (state.get("execution_results") or [])
        if not r.get("skipped")
    ]

    skip_reason: str | None = None
    if approval == "rejected":
        skip_reason = "approval_rejected"
    elif not executed:
        skip_reason = "no_executed_actions"

    plan = state.get("chosen_plan") or []
    action_type = (plan[0].get("action_type") if plan else None) or "restart_service"
    signature = diagnosis.get("root_cause_signature") or "unknown"

    if skip_reason:
        payload = {"skipped": True, "reason": skip_reason}
        await write_agent_event(
            incident_id=incident_id,
            agent_name="tutor",
            step_type="learning_update",
            input_summary={"resolved": resolved, "skip_reason": skip_reason},
            output=payload,
            reasoning=f"Skipped learning update ({skip_reason}).",
            confidence=1.0,
            evidence=payload,
        )
        return {}

    resolve_ms = None
    payload: dict[str, Any]
    if incident_id:
        async with SessionLocal() as session:
            inc = await session.get(Incident, UUID(str(incident_id)))
            if inc:
                resolve_ms = inc.time_to_resolve_ms
                signature = inc.root_cause_signature or signature

            row = await session.get(ActionEffectiveness, (signature, action_type))
            if row is None:
                row = ActionEffectiveness(
                    root_cause_signature=signature,
                    action_type=action_type,
                    success_count=0,
                    failure_count=0,
                )
                session.add(row)

            if resolved:
                row.success_count = int(row.success_count or 0) + 1
                if resolve_ms is not None:
                    if row.avg_time_to_resolve_ms is None:
                        row.avg_time_to_resolve_ms = resolve_ms
                    else:
                        n = max(1, row.success_count)
                        row.avg_time_to_resolve_ms = int(
                            ((row.avg_time_to_resolve_ms * (n - 1)) + resolve_ms) / n
                        )
            else:
                row.failure_count = int(row.failure_count or 0) + 1
            row.last_updated = datetime.now(timezone.utc)
            await session.commit()

            payload = {
                "root_cause_signature": signature,
                "action_type": action_type,
                "success_count": row.success_count,
                "failure_count": row.failure_count,
                "avg_time_to_resolve_ms": row.avg_time_to_resolve_ms,
            }
    else:
        payload = {"skipped": True}

    await write_agent_event(
        incident_id=incident_id,
        agent_name="tutor",
        step_type="learning_update",
        input_summary={"resolved": resolved},
        output=payload,
        reasoning=(
            f"Updated action_effectiveness for ({signature}, {action_type}): "
            + ("success+1" if resolved else "failure+1")
        ),
        confidence=1.0,
        evidence=payload,
    )
    return {}
