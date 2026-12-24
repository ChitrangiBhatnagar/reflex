"""Phase 3 read APIs for verifying the data layer."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import AuthContext, require_scope, SCOPE_READ, SCOPE_WRITE
from app.audit import audit_event
from app.db.models import ActionEffectiveness, AgentEvent, Incident
from app.db.session import get_session
from app.memory import collection_stats, search_similar
from app.ws_auth import mint_ws_token

router = APIRouter(prefix="/api", tags=["data"])


def _incident_summary(incident: Incident) -> dict[str, Any]:
    return {
        "id": str(incident.id),
        "status": incident.status,
        "severity": incident.severity,
        "affected_services": incident.affected_services,
        "root_cause_signature": incident.root_cause_signature,
        "scenario_id": incident.scenario_id,
        "created_at": incident.created_at.isoformat() if incident.created_at else None,
        "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
    }


def _event_row(e: AgentEvent) -> dict[str, Any]:
    return {
        "id": str(e.id),
        "incident_id": str(e.incident_id) if e.incident_id else None,
        "agent_name": e.agent_name,
        "step_type": e.step_type,
        "reasoning": e.reasoning,
        "confidence": e.confidence,
        "evidence": e.evidence,
        "output": e.output,
        "created_at": e.created_at.isoformat() if e.created_at else None,
    }


@router.get("/incidents")
async def list_incidents(
    status: str | None = None,
    service: str | None = None,
    severity: str | None = None,
    session: AsyncSession = Depends(get_session),
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    stmt = select(Incident).order_by(Incident.created_at.desc())
    if status:
        stmt = stmt.where(Incident.status == status)
    if severity:
        stmt = stmt.where(Incident.severity == severity)
    rows = (await session.execute(stmt)).scalars().all()
    if service:
        rows = [r for r in rows if service in (r.affected_services or [])]
    return {
        "count": len(rows),
        "incidents": [_incident_summary(r) for r in rows],
    }


@router.get("/incidents/{incident_id}")
async def get_incident(
    incident_id: UUID,
    session: AsyncSession = Depends(get_session),
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    stmt = (
        select(Incident)
        .where(Incident.id == incident_id)
        .options(
            selectinload(Incident.signals),
            selectinload(Incident.agent_events),
            selectinload(Incident.actions),
        )
    )
    incident = (await session.execute(stmt)).scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=404, detail="incident not found")

    events = sorted(incident.agent_events, key=lambda e: e.created_at)
    return {
        "id": str(incident.id),
        "status": incident.status,
        "severity": incident.severity,
        "affected_services": incident.affected_services,
        "root_cause_signature": incident.root_cause_signature,
        "root_cause_summary": incident.root_cause_summary,
        "time_to_detect_ms": incident.time_to_detect_ms,
        "time_to_resolve_ms": incident.time_to_resolve_ms,
        "scenario_id": incident.scenario_id,
        "created_at": incident.created_at.isoformat() if incident.created_at else None,
        "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
        "signals": [
            {
                "id": str(s.id),
                "service": s.service,
                "metric": s.metric,
                "value": s.value,
                "baseline": s.baseline,
                "z_score": s.z_score,
                "detected_at": s.detected_at.isoformat() if s.detected_at else None,
            }
            for s in incident.signals
        ],
        "agent_events": [_event_row(e) for e in events],
        "actions": [
            {
                "id": str(a.id),
                "action_type": a.action_type,
                "target_service": a.target_service,
                "risk_tier": a.risk_tier,
                "status": a.status,
                "is_chosen": a.is_chosen,
                "outcome": a.outcome,
            }
            for a in incident.actions
        ],
    }


@router.get("/incidents/{incident_id}/events")
async def list_events(
    incident_id: UUID,
    session: AsyncSession = Depends(get_session),
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    stmt = (
        select(AgentEvent)
        .where(AgentEvent.incident_id == incident_id)
        .order_by(AgentEvent.created_at.asc())
    )
    rows = (await session.execute(stmt)).scalars().all()
    return {
        "incident_id": str(incident_id),
        "count": len(rows),
        "events": [_event_row(e) for e in rows],
    }


@router.get("/events/recent")
async def recent_events(
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    """Global agent event stream seed for the Ops Console timeline."""
    stmt = select(AgentEvent).order_by(AgentEvent.created_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    events = [_event_row(e) for e in reversed(rows)]
    return {"count": len(events), "events": events}


@router.get("/events/ws-token")
async def events_ws_token(
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, str]:
    """Mint a short-lived token for browser WebSocket connections (server-side proxy only)."""
    token = mint_ws_token()
    return {"token": token, "expires_in_seconds": "120"}


@router.get("/learning/effectiveness")
async def learning_effectiveness(
    session: AsyncSession = Depends(get_session),
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    rows = (
        await session.execute(select(ActionEffectiveness).order_by(ActionEffectiveness.last_updated.desc()))
    ).scalars().all()
    return {
        "count": len(rows),
        "rows": [
            {
                "root_cause_signature": r.root_cause_signature,
                "action_type": r.action_type,
                "success_count": r.success_count,
                "failure_count": r.failure_count,
                "avg_time_to_resolve_ms": r.avg_time_to_resolve_ms,
                "last_updated": r.last_updated.isoformat() if r.last_updated else None,
            }
            for r in rows
        ],
    }


@router.get("/memory/stats")
async def memory_stats(
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    return collection_stats()


@router.get("/memory/map")
async def memory_map(
    limit: int = Query(100, ge=1, le=500),
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    """2D projection of incident_memory vectors (PCA-style via first two dims + norm)."""
    from app.memory import COLLECTION, ensure_incident_memory_collection, get_qdrant

    client = get_qdrant()
    ensure_incident_memory_collection(client)
    points, _ = client.scroll(collection_name=COLLECTION, limit=limit, with_vectors=True, with_payload=True)
    projected = []
    for p in points:
        vec = p.vector or []
        if isinstance(vec, dict):
            vec = next(iter(vec.values()), [])
        x = float(vec[0]) if len(vec) > 0 else 0.0
        y = float(vec[1]) if len(vec) > 1 else 0.0
        projected.append(
            {
                "id": str(p.id),
                "x": x,
                "y": y,
                "payload": p.payload,
            }
        )
    return {"count": len(projected), "points": projected}


@router.get("/memory/similar/{incident_id}")
async def memory_similar_incident(
    incident_id: UUID,
    limit: int = Query(5, ge=1, le=20),
    session: AsyncSession = Depends(get_session),
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    incident = await session.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="incident not found")
    text = f"{', '.join(incident.affected_services or [])} {incident.root_cause_summary or ''}"
    return {
        "incident_id": str(incident_id),
        "query": text.strip(),
        "results": search_similar(text.strip() or "incident", limit=limit),
    }


@router.get("/memory/similar")
async def memory_similar(
    q: str = Query(..., min_length=3, description="Symptom / root-cause text to embed and search"),
    limit: int = Query(5, ge=1, le=20),
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    return {"query": q, "results": search_similar(q, limit=limit)}


@router.post("/incidents/run")
async def run_incident(
    body: dict[str, Any] | None = None,
    auth: AuthContext = Depends(require_scope(SCOPE_WRITE)),
) -> dict[str, Any]:
    """Manually start an agent graph run (without chaos)."""
    from app.runner import start_incident_graph

    body = body or {}
    audit_event(
        actor=auth.key_id,
        action="incident.run",
        resource="manual",
        detail=body,
    )
    return await start_incident_graph(
        scenario_id=body.get("scenario_id"),
        severity=body.get("severity", "medium"),
        affected_services=body.get("affected_services") or ["orders-svc"],
        raw_signals=body.get("raw_signals"),
    )
