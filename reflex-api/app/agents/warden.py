"""Warden — deterministic risk-tier policy; may interrupt for human approval."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from langgraph.types import interrupt
from sqlalchemy import select

from app.db.models import Action, Approval, Incident
from app.db.session import SessionLocal
from app.events import publish_event, set_incident_status, write_agent_event
from app.grace import get_grace_deadline, schedule_tier2_grace, set_grace_deadline, tier2_grace_seconds
from app.state import ReflexState


async def warden(state: ReflexState) -> dict[str, Any]:
    """Policy node.

    Side-effect writes that must not double-fire on resume happen only AFTER
    interrupt() returns (or on the auto-approve path).
    """
    incident_id = state.get("incident_id")
    plan = list(state.get("chosen_plan") or [])
    tiers = [int(a.get("risk_tier") or 1) for a in plan]
    max_tier = max(tiers) if tiers else 1
    needs_approval = max_tier >= 2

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
            action_ids = [str(r.id) for r in rows]

    if needs_approval:
        grace_seconds = tier2_grace_seconds()
        grace_deadline: str | None = None
        already_waiting = False
        if incident_id:
            async with SessionLocal() as session:
                inc = await session.get(Incident, UUID(str(incident_id)))
                already_waiting = inc is not None and inc.status == "awaiting_approval"
                if not already_waiting:
                    await set_incident_status(session, incident_id, "awaiting_approval")

        if max_tier == 2 and incident_id and not already_waiting:
            grace_deadline = await set_grace_deadline(str(incident_id), grace_seconds)
            schedule_tier2_grace(str(incident_id), grace_seconds)
        elif max_tier == 2 and incident_id:
            grace_deadline = await get_grace_deadline(str(incident_id))

        payload = {
            "incident_id": incident_id,
            "plan": plan,
            "action_ids": action_ids,
            "reasoning": (
                "Plan includes Tier 2 actions; pausing for human approval "
                f"(auto-approves in {grace_seconds}s if no decision)."
                if max_tier == 2
                else "Plan includes Tier 3 actions; explicit human approval required."
            ),
            "evidence": {"max_risk_tier": max_tier, "tiers": tiers},
            "max_risk_tier": max_tier,
            "grace_deadline": grace_deadline,
            "grace_seconds": grace_seconds if max_tier == 2 else None,
        }
        if incident_id and not already_waiting:
            await publish_event("approval_pending", payload)

        decision_payload = interrupt(payload)
        decision = "approved"
        via: str | None = None
        if isinstance(decision_payload, dict):
            decision = decision_payload.get("decision", "approved")
            via = decision_payload.get("via")
        elif isinstance(decision_payload, str):
            decision = decision_payload

        approval_status = "approved" if decision == "approved" else "rejected"
        if approval_status == "approved" and via == "grace_period":
            approval_decision = "auto_approved_grace_period"
            decided_by = "warden_grace_timer"
        else:
            approval_decision = approval_status
            decided_by = "human"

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
                            decision=approval_decision,
                            decided_by=decided_by,
                            reasoning_snapshot=payload,
                        )
                    )
                await session.commit()

        await write_agent_event(
            incident_id=incident_id,
            agent_name="warden",
            step_type="approval_decided",
            input_summary={"plan": plan},
            output={
                "approval_status": approval_status,
                "decision": decision,
                "via": via,
                "approval_decision": approval_decision,
            },
            reasoning=(
                f"Grace-period auto-approved Tier-2 plan after {grace_seconds}s."
                if via == "grace_period"
                else f"Human decision received: {approval_status}."
            ),
            confidence=1.0,
            evidence=payload,
        )
        return {
            "approval_status": approval_status,
            "pending_approval": None,
            "status": "executing" if approval_status == "approved" else "failed",
        }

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
                            decision="approved",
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
