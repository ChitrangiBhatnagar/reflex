"""Strategist — remediation plan scored with action_effectiveness."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, update

from app.agents.helpers import action_library, pick_plan_for_signature, target_service_from_signature
from app.db.models import Action, ActionEffectiveness
from app.db.session import SessionLocal
from app.events import set_incident_status, write_agent_event
from app.llm_client import chat_json_async, strip_llm_meta
from app.plan_validation import normalize_plan_steps
from app.state import ReflexState


async def strategist(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    diagnosis = state.get("diagnosis") or {}
    excluded = list(state.get("excluded_actions") or [])
    signature = diagnosis.get("root_cause_signature") or "unknown"
    diagnosed_service = diagnosis.get("service")
    affected = []
    if incident_id:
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
    primary = target_service_from_signature(
        signature, affected, diagnosed_service=diagnosed_service
    )
    # normalize_plan_steps falls back to affected[0]; keep the diagnosed service first.
    affected = [primary] + [s for s in affected if s != primary]

    async with SessionLocal() as session:
        rows = (await session.execute(select(ActionEffectiveness))).scalars().all()
        effectiveness = {
            (r.root_cause_signature, r.action_type): {
                "success_count": r.success_count,
                "failure_count": r.failure_count,
            }
            for r in rows
        }

    candidates, chosen = pick_plan_for_signature(
        signature,
        affected,
        effectiveness,
        excluded,
        diagnosed_service=diagnosed_service,
    )
    llm_raw = await chat_json_async(
        system="Pick an SRE remediation plan. Return JSON candidates + chosen_plan.",
        user=(
            f"diagnosis={diagnosis}\nlibrary={action_library()}\n"
            f"effectiveness={ {f'{k[0]}|{k[1]}': v for k, v in effectiveness.items()} }\n"
            f"excluded={excluded}\nfallback_chosen={chosen}"
        ),
        fallback={"candidates": candidates, "chosen_plan": chosen},
    )
    llm_body, llm_meta = strip_llm_meta(dict(llm_raw))
    candidate_actions = normalize_plan_steps(
        llm_body.get("candidates"),
        affected=affected,
        fallback=candidates,
    )
    chosen_plan = normalize_plan_steps(
        llm_body.get("chosen_plan"),
        affected=affected,
        fallback=chosen,
    )
    if not chosen_plan and candidate_actions:
        chosen_plan = candidate_actions[:1]

    chosen_with_ids: list[dict[str, Any]] = []
    if incident_id:
        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, "planning")
            await session.execute(
                update(Action)
                .where(
                    Action.incident_id == UUID(str(incident_id)),
                    Action.is_chosen.is_(True),
                )
                .values(is_chosen=False)
            )
            for c in candidate_actions:
                session.add(
                    Action(
                        incident_id=UUID(str(incident_id)),
                        action_type=c["action_type"],
                        target_service=c["target_service"],
                        params=c.get("params") or {},
                        risk_tier=int(c["risk_tier"]),
                        predicted_effectiveness=float(c.get("predicted_effectiveness") or 0.5),
                        status="proposed",
                        is_chosen=False,
                    )
                )
            for c in chosen_plan:
                action_id = uuid4()
                session.add(
                    Action(
                        id=action_id,
                        incident_id=UUID(str(incident_id)),
                        action_type=c["action_type"],
                        target_service=c["target_service"],
                        params=c.get("params") or {},
                        risk_tier=int(c["risk_tier"]),
                        predicted_effectiveness=float(c.get("predicted_effectiveness") or 0.5),
                        status="proposed",
                        is_chosen=True,
                    )
                )
                chosen_with_ids.append({**c, "action_id": str(action_id)})
            await session.commit()
    else:
        chosen_with_ids = [{**c, "action_id": str(uuid4())} for c in chosen_plan]

    await write_agent_event(
        incident_id=incident_id,
        agent_name="strategist",
        step_type="plan",
        input_summary={"signature": signature, "excluded": excluded},
        output={"candidates": candidate_actions, "chosen_plan": chosen_with_ids},
        reasoning=(
            "Scored remediation candidates using action_effectiveness "
            f"for signature={signature}; chose "
            f"{[c.get('action_type') for c in chosen_with_ids]}."
        ),
        confidence=0.8,
        evidence={
            "effectiveness_keys": [f"{a}|{b}" for a, b in list(effectiveness.keys())[:5]],
            "llm": llm_meta,
        },
    )
    return {
        "candidate_actions": candidate_actions,
        "chosen_plan": chosen_with_ids or chosen_plan,
        "status": "planning",
    }
