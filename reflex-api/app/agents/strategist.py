"""Strategist — remediation plan scored with action_effectiveness."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.agents.helpers import action_library, pick_plan_for_signature
from app.db.models import Action, ActionEffectiveness
from app.db.session import SessionLocal
from app.events import set_incident_status, write_agent_event
from app.llm_client import chat_json
from app.state import ReflexState


async def strategist(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    diagnosis = state.get("diagnosis") or {}
    excluded = list(state.get("excluded_actions") or [])
    signature = diagnosis.get("root_cause_signature") or "unknown"
    affected = []
    if incident_id:
        from uuid import UUID

        from app.db.models import Incident

        async with SessionLocal() as session:
            inc = await session.get(Incident, UUID(str(incident_id)))
            if inc:
                affected = list(inc.affected_services or [])
    if not affected:
        affected = [
            s.get("service")
            for s in (state.get("correlated_signals") or [])
            if s.get("service")
        ]
        affected = list(dict.fromkeys(affected))

    async with SessionLocal() as session:
        rows = (await session.execute(select(ActionEffectiveness))).scalars().all()
        effectiveness = {
            (r.root_cause_signature, r.action_type): {
                "success_count": r.success_count,
                "failure_count": r.failure_count,
            }
            for r in rows
        }

    candidates, chosen = pick_plan_for_signature(signature, affected, effectiveness, excluded)
    # Allow LLM to reorder but keep effectiveness-aware fallback.
    llm = chat_json(
        system="Pick an SRE remediation plan. Return JSON candidates + chosen_plan.",
        user=(
            f"diagnosis={diagnosis}\nlibrary={action_library()}\n"
            f"effectiveness={ {f'{k[0]}|{k[1]}': v for k, v in effectiveness.items()} }\n"
            f"excluded={excluded}\nfallback_chosen={chosen}"
        ),
        fallback={"candidates": candidates, "chosen_plan": chosen},
    )
    candidate_actions = llm.get("candidates") or candidates
    chosen_plan = llm.get("chosen_plan") or chosen
    if not chosen_plan and candidate_actions:
        chosen_plan = candidate_actions[:1]

    # Persist proposed/chosen actions
    if incident_id:
        from uuid import UUID

        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, "planning")
            for c in candidate_actions:
                session.add(
                    Action(
                        incident_id=UUID(str(incident_id)),
                        action_type=c.get("action_type", "restart_service"),
                        target_service=c.get("target_service", affected[0] if affected else "gateway"),
                        params=c.get("params") or {},
                        risk_tier=int(c.get("risk_tier") or 1),
                        predicted_effectiveness=float(c.get("predicted_effectiveness") or 0.5),
                        status="proposed",
                        is_chosen=False,
                    )
                )
            for c in chosen_plan:
                session.add(
                    Action(
                        incident_id=UUID(str(incident_id)),
                        action_type=c.get("action_type", "restart_service"),
                        target_service=c.get("target_service", affected[0] if affected else "gateway"),
                        params=c.get("params") or {},
                        risk_tier=int(c.get("risk_tier") or 1),
                        predicted_effectiveness=float(c.get("predicted_effectiveness") or 0.5),
                        status="proposed",
                        is_chosen=True,
                    )
                )
            await session.commit()

    await write_agent_event(
        incident_id=incident_id,
        agent_name="strategist",
        step_type="plan",
        input_summary={"signature": signature, "excluded": excluded},
        output={"candidates": candidate_actions, "chosen_plan": chosen_plan},
        reasoning=(
            "Scored remediation candidates using action_effectiveness "
            f"for signature={signature}; chose "
            f"{[c.get('action_type') for c in chosen_plan]}."
        ),
        confidence=0.8,
        evidence={"effectiveness_keys": [f"{a}|{b}" for a, b in list(effectiveness.keys())[:5]]},
    )
    return {
        "candidate_actions": candidate_actions,
        "chosen_plan": chosen_plan,
        "status": "planning",
    }
