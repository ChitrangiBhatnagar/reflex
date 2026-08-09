"""Warden — deterministic risk-tier policy; may interrupt for human approval."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from langgraph.types import interrupt
from sqlalchemy import select

from app.db.models import Action, Approval
from app.db.session import SessionLocal
from app.events import set_incident_status, write_agent_event
from app.state import ReflexState


async def warden(state: ReflexState) -> dict[str, Any]:
    """Policy node.

    Side-effect writes that must not double-fire on resume happen only AFTER
    interrupt() returns (or on the auto-approve path).
    """
    incident_id = state.get("incident_id")
    plan = list(state.get("chosen_plan") or [])
    needs_approval = any(int(a.get("risk_tier") or 1) >= 2 for a in plan)

    # Resolve chosen action ids without writing approval rows yet (idempotent).
    action_ids: list[str] = []
    if incident_id:
        async with SessionLocal() as session:
            rows = (
                await session.execute(
                    select(Action).where(
                        Action.incident_id == UUID(str(incident_id)),
                        Action.is_chosen.is_(True),
                    )
                )
            ).scalars().all()
            # Prefer newest chosen rows matching plan action types.
            action_ids = [str(r.id) for r in rows]

    if needs_approval:
        payload = {
            "incident_id": incident_id,
            "plan": plan,
            "action_ids": action_ids,
            "reasoning": "Plan includes Tier 2/3 actions; pausing for human approval.",
            "evidence": {"max_risk_tier": max(int(a.get("risk_tier") or 1) for a in plan)},
        }
        # Status update is idempotent on resume; do NOT write agent_events before interrupt.
        if incident_id:
            async with SessionLocal() as session:
                await set_incident_status(session, incident_id, "awaiting_approval")

        # Pause here. On resume, decision is the return value of interrupt().
        decision_payload = interrupt(payload)
        decision = "approved"
        if isinstance(decision_payload, dict):
            decision = decision_payload.get("decision", "approved")
        elif isinstance(decision_payload, str):
            decision = decision_payload

        approval_status = "approved" if decision == "approved" else "rejected"

        # Post-interrupt side effects (safe: only runs once after resume).
        if incident_id:
            async with SessionLocal() as session:
                status = "executing" if approval_status == "approved" else "failed"
                await set_incident_status(session, incident_id, status)
                for aid in action_ids:
                    action = await session.get(Action, UUID(aid))
                    if not action:
                        continue
                    action.status = "approved" if approval_status == "approved" else "rejected"
                    session.add(
                        Approval(
                            action_id=action.id,
                            decision=approval_status,
                            decided_by="human",
                            reasoning_snapshot=payload,
                        )
                    )
                await session.commit()

        await write_agent_event(
            incident_id=incident_id,
            agent_name="warden",
            step_type="approval_decided",
            input_summary={"plan": plan},
            output={"approval_status": approval_status, "decision": decision},
            reasoning=f"Human decision received: {approval_status}.",
            confidence=1.0,
            evidence=payload,
        )
        return {
            "approval_status": approval_status,
            "pending_approval": None,
            "status": "executing" if approval_status == "approved" else "failed",
        }

    # Tier-1 only — autonomous.
    if incident_id:
        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, "executing")
            for aid in action_ids:
                action = await session.get(Action, UUID(aid))
                if action:
                    action.status = "approved"
                    session.add(
                        Approval(
                            action_id=action.id,
                            decision="auto_approved_grace_period",
                            decided_by="warden",
                            reasoning_snapshot={"tier": 1, "plan": plan},
                        )
                    )
            await session.commit()

    await write_agent_event(
        incident_id=incident_id,
        agent_name="warden",
        step_type="approval_request",
        input_summary={"plan": plan},
        output={"approval_status": "auto_approved"},
        reasoning="All chosen actions are Tier 1; auto-approving under policy.",
        confidence=1.0,
        evidence={"policy": "tier1_autonomous"},
    )
    return {"approval_status": "auto_approved", "status": "executing"}
