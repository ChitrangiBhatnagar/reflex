"""Warden — deterministic risk-tier policy; may interrupt for human approval."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from langgraph.types import interrupt
from sqlalchemy import select

from app.db.models import Action, Approval, Incident
from app.db.session import SessionLocal
from app.events import publish_event, set_incident_status, write_agent_event
from app.grace import (
    get_approval_deadline,
    schedule_tier2_approval_timeout,
    set_approval_deadline,
    tier2_approval_timeout_seconds,
)
from app.plan_validation import policy_max_tier
from app.state import ReflexState
from app.topology import ACTION_RISK_TIERS


async def warden(state: ReflexState) -> dict[str, Any]:
    """Policy node.

    Side-effect writes that must not double-fire on resume happen only AFTER
    interrupt() returns (or on the auto-approve path).
    """
    incident_id = state.get("incident_id")
    plan = list(state.get("chosen_plan") or [])
    max_tier = policy_max_tier(plan)
    policy_tiers = [int(ACTION_RISK_TIERS.get(s["action_type"], 1)) for s in plan]
    needs_approval = max_tier >= 2

    plan_action_ids = [str(s["action_id"]) for s in plan if s.get("action_id")]
    action_ids: list[str] = list(plan_action_ids)
    if incident_id and not action_ids:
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
        timeout_seconds = tier2_approval_timeout_seconds()
        approval_deadline: str | None = None
        already_waiting = False
        if incident_id:
            async with SessionLocal() as session:
                inc = await session.get(Incident, UUID(str(incident_id)))
                already_waiting = inc is not None and inc.status == "awaiting_approval"
                if not already_waiting:
                    await set_incident_status(session, incident_id, "awaiting_approval")

        if incident_id and not already_waiting:
            approval_deadline = await set_approval_deadline(str(incident_id), timeout_seconds)
            schedule_tier2_approval_timeout(str(incident_id), timeout_seconds)
        elif incident_id:
            approval_deadline = await get_approval_deadline(str(incident_id))

        patch_params = {}
        for step in plan:
            if step.get("action_type") == "apply_code_patch":
                patch_params = dict(step.get("params") or {})
                break
        payload = {
            "incident_id": incident_id,
            "plan": plan,
            "action_ids": action_ids,
            "reasoning": (
                "Plan includes Tier 2 actions; explicit human approval required "
                f"(rejects automatically after {timeout_seconds}s if no decision)."
                if max_tier == 2
                else "Plan includes Tier 3 actions; explicit human approval required."
            ),
            "evidence": {
                "max_risk_tier": max_tier,
                "policy_tiers": policy_tiers,
                "diff": patch_params.get("diff"),
                "test": patch_params.get("test"),
                "patch_ok": patch_params.get("patch_ok"),
            },
            "diff": patch_params.get("diff"),
            "test": patch_params.get("test"),
            "patch_ok": patch_params.get("patch_ok"),
            "pr_title": patch_params.get("pr_title"),
            "pr_body": patch_params.get("pr_body"),
            "summary": patch_params.get("summary"),
            "max_risk_tier": max_tier,
            "approval_deadline": approval_deadline,
            "approval_timeout_seconds": timeout_seconds if max_tier >= 2 else None,
        }
        if incident_id and not already_waiting:
            await publish_event("approval_pending", payload)
            await write_agent_event(
                incident_id=incident_id,
                agent_name="warden",
                step_type="approval_request",
                input_summary={"plan": [{"action_type": s.get("action_type")} for s in plan]},
                output={
                    "approval_status": "pending",
                    "patch_ok": patch_params.get("patch_ok"),
                    "test": patch_params.get("test"),
                },
                reasoning=(
                    "Waiting for approval. "
                    + (
                        "Proposed patch tests passed."
                        if patch_params.get("patch_ok")
                        else "Proposed patch tests did not pass."
                        if patch_params
                        else payload["reasoning"]
                    )
                ),
                confidence=1.0,
                evidence={
                    "diff": patch_params.get("diff"),
                    "patch_ok": patch_params.get("patch_ok"),
                    "test_stdout": (patch_params.get("test") or {}).get("stdout"),
                    "test_stderr": (patch_params.get("test") or {}).get("stderr"),
                },
            )

        decision_payload = interrupt(payload)
        via: str | None = None
        raw_decision: object = None
        if isinstance(decision_payload, dict):
            raw_decision = decision_payload.get("decision")
            via = decision_payload.get("via")
        elif isinstance(decision_payload, str):
            raw_decision = decision_payload

        approval_status = "approved" if raw_decision == "approved" else "rejected"
        approval_decision = approval_status
        decided_by = "human" if via != "approval_timeout" else "approval_timeout"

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
                "decision": raw_decision,
                "via": via,
                "approval_decision": approval_decision,
            },
            reasoning=f"Approval decision: {approval_status}" + (f" (via {via})" if via else "."),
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
        reasoning="All chosen actions are Tier 1 under policy; auto-approving.",
        confidence=1.0,
        evidence={"policy": "tier1_autonomous", "max_risk_tier": max_tier},
    )
    return {"approval_status": "auto_approved", "status": "executing"}
