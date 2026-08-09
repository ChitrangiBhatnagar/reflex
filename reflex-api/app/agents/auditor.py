"""Auditor — verify remediation using the same probe rigor as Sentinel."""

from __future__ import annotations

import asyncio
from typing import Any

from app.agents.helpers import probe_mesh_signals
from app.events import set_incident_status, write_agent_event
from app.state import ReflexState


async def auditor(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    wait_s = float((__import__("os").getenv("AUDITOR_WAIT_SECONDS", "3")))
    await asyncio.sleep(wait_s)

    affected = []
    diagnosis = state.get("diagnosis") or {}
    if incident_id:
        from uuid import UUID

        from app.db.models import Incident
        from app.db.session import SessionLocal

        async with SessionLocal() as session:
            inc = await session.get(Incident, UUID(str(incident_id)))
            if inc:
                affected = list(inc.affected_services or [])

    signals = await probe_mesh_signals()
    focus = [s for s in signals if not affected or s.get("service") in affected]
    still = []
    for s in focus:
        z = abs(float(s.get("z_score") or 0))
        if (s.get("ok") is False) or z >= 2.5 or s.get("chaos_faults"):
            still.append(s.get("service"))
    still_anomalous = sorted(set(still))
    resolved = len(still_anomalous) == 0
    retries = int(state.get("retries") or 0)
    max_retries = int(state.get("max_retries") or 2)

    verification = {
        "resolved": resolved,
        "still_anomalous": still_anomalous,
        "retries": retries,
        "max_retries": max_retries,
    }

    await write_agent_event(
        incident_id=incident_id,
        agent_name="auditor",
        step_type="verification",
        input_summary={"wait_seconds": wait_s, "affected": affected},
        output=verification,
        reasoning=(
            "Re-probed mesh after remediation. "
            + ("All clear." if resolved else f"Still anomalous: {still_anomalous}.")
        ),
        confidence=0.88,
        evidence={"focus_signals": focus[:6]},
    )

    if resolved:
        status = "resolved"
        next_retries = retries
    elif retries + 1 < max_retries:
        status = "planning"
        next_retries = retries + 1
    else:
        status = "escalated"
        next_retries = retries + 1

    if incident_id:
        from app.db.session import SessionLocal

        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, status)

    # Exclude failed action types on retry.
    excluded = list(state.get("excluded_actions") or [])
    if not resolved:
        for step in state.get("chosen_plan") or []:
            at = step.get("action_type")
            if at and at not in excluded:
                excluded.append(at)

    return {
        "verification_result": verification,
        "retries": next_retries,
        "excluded_actions": excluded,
        "status": status,
    }
