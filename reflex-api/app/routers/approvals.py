"""Approvals inbox + resume interrupted graphs."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import AuthContext, require_scope, SCOPE_APPROVE, SCOPE_READ
from app.audit import audit_event
from app.db.models import Action, Incident
from app.db.session import get_session
from app.grace import cancel_grace, clear_grace_deadline, grace_meta_for_incident, tier2_grace_seconds
from app.runner import resume_incident_graph

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


class DecideBody(BaseModel):
    decision: Literal["approved", "rejected"]


@router.get("/pending")
async def pending_approvals(
    session: AsyncSession = Depends(get_session),
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    stmt = (
        select(Incident)
        .where(Incident.status == "awaiting_approval")
        .options(selectinload(Incident.actions))
        .order_by(Incident.created_at.desc())
    )
    incidents = (await session.execute(stmt)).scalars().all()
    items = []
    for inc in incidents:
        chosen = [a for a in inc.actions if a.is_chosen]
        max_tier = max((a.risk_tier for a in chosen), default=1)
        grace = await grace_meta_for_incident(str(inc.id))
        items.append(
            {
                "incident_id": str(inc.id),
                "severity": inc.severity,
                "affected_services": inc.affected_services,
                "root_cause_signature": inc.root_cause_signature,
                "root_cause_summary": inc.root_cause_summary,
                "max_risk_tier": max_tier,
                "grace_deadline": grace.get("grace_deadline") if grace else None,
                "grace_seconds_remaining": grace.get("grace_seconds_remaining") if grace else None,
                "tier2_grace_seconds": tier2_grace_seconds() if max_tier == 2 else None,
                "actions": [
                    {
                        "id": str(a.id),
                        "action_type": a.action_type,
                        "target_service": a.target_service,
                        "risk_tier": a.risk_tier,
                        "predicted_effectiveness": a.predicted_effectiveness,
                        "status": a.status,
                    }
                    for a in chosen
                ],
            }
        )
    return {"count": len(items), "pending": items}


@router.post("/{action_id}/decide")
async def decide(
    action_id: UUID,
    body: DecideBody,
    session: AsyncSession = Depends(get_session),
    auth: AuthContext = Depends(require_scope(SCOPE_APPROVE)),
) -> dict[str, Any]:
    action = await session.get(Action, action_id)
    if not action or not action.incident_id:
        raise HTTPException(status_code=404, detail="action not found")

    incident = await session.get(Incident, action.incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="incident not found")

    cancel_grace(str(incident.id))
    await clear_grace_deadline(str(incident.id))

    audit_event(
        actor=auth.key_id,
        action="approval.decide",
        resource=str(action_id),
        detail={"decision": body.decision, "incident_id": str(incident.id)},
    )
    result = await resume_incident_graph(incident.id, body.decision)
    return {"ok": True, "action_id": str(action_id), "resume": result}
