"""Start / resume Reflex LangGraph runs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from langgraph.types import Command

from app.db.models import Incident, Signal
from app.db.session import SessionLocal
from app.events import publish_event
from app.graph import get_graph
from app.topology import SERVICE_TOPOLOGY


async def create_incident(
    *,
    severity: str = "high",
    affected_services: list[str] | None = None,
    scenario_id: str | None = None,
    raw_signals: list[dict[str, Any]] | None = None,
) -> Incident:
    async with SessionLocal() as session:
        incident = Incident(
            id=uuid4(),
            status="detected",
            severity=severity,
            affected_services=affected_services or ["unknown"],
            scenario_id=scenario_id,
            created_at=datetime.now(timezone.utc),
            time_to_detect_ms=0,
        )
        session.add(incident)
        await session.flush()
        for s in raw_signals or []:
            session.add(
                Signal(
                    service=s.get("service", "unknown"),
                    metric=s.get("metric", "unknown"),
                    value=float(s.get("value") or 0),
                    baseline=s.get("baseline"),
                    z_score=s.get("z_score"),
                    incident_id=incident.id,
                )
            )
        await session.commit()
        await session.refresh(incident)
        return incident


async def start_incident_graph(
    *,
    scenario_id: str | None = None,
    severity: str = "high",
    affected_services: list[str] | None = None,
    raw_signals: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    incident = await create_incident(
        severity=severity,
        affected_services=affected_services,
        scenario_id=scenario_id,
        raw_signals=raw_signals,
    )
    graph = await get_graph()
    config = {"configurable": {"thread_id": str(incident.id)}}
    initial = {
        "incident_id": str(incident.id),
        "raw_signals": raw_signals or [],
        "correlated_signals": [],
        "service_topology": SERVICE_TOPOLOGY,
        "diagnosis": None,
        "candidate_actions": [],
        "chosen_plan": [],
        "approval_status": None,
        "execution_results": [],
        "verification_result": None,
        "retries": 0,
        "max_retries": int((__import__("os").getenv("MAX_RETRIES", "2"))),
        "excluded_actions": [],
        "scenario_id": scenario_id,
        "pending_approval": None,
        "incident_formed": True,
        "status": "detected",
    }
    try:
        result = await graph.ainvoke(initial, config=config)
    except Exception as exc:  # noqa: BLE001
        # Some LangGraph versions surface GraphInterrupt; treat as paused-for-approval.
        name = exc.__class__.__name__
        if "Interrupt" in name:
            snapshot = await graph.aget_state(config)
            return {
                "incident_id": str(incident.id),
                "status": "awaiting_approval",
                "approval_status": "pending",
                "interrupted": True,
                "interrupt": str(exc),
                "next": list(snapshot.next) if snapshot else [],
            }
        raise

    interrupted = False
    snapshot = await graph.aget_state(config)
    if snapshot and snapshot.tasks:
        for task in snapshot.tasks:
            if getattr(task, "interrupts", None):
                interrupted = True
                break
    # Also detect via values / interrupts attribute on snapshot
    if snapshot and getattr(snapshot, "interrupts", None):
        interrupted = True
    if interrupted or (snapshot and snapshot.next and "warden" in str(snapshot.next)):
        # If still sitting on warden after invoke, approval is pending.
        if snapshot and any("warden" in str(n) for n in (snapshot.next or ())):
            interrupted = True

    status = result.get("status")
    if interrupted:
        status = "awaiting_approval"

    await publish_event(
        "incident_status",
        {"incident_id": str(incident.id), "status": status, "interrupted": interrupted},
    )
    return {
        "incident_id": str(incident.id),
        "status": status,
        "approval_status": result.get("approval_status") or ("pending" if interrupted else None),
        "interrupted": interrupted,
        "verification_result": result.get("verification_result"),
        "diagnosis": result.get("diagnosis"),
    }


async def resume_incident_graph(
    incident_id: str | UUID,
    decision: str,
    *,
    via: str | None = None,
) -> dict[str, Any]:
    from app.grace import cancel_grace, clear_grace_deadline

    cancel_grace(str(incident_id))
    await clear_grace_deadline(str(incident_id))

    graph = await get_graph()
    config = {"configurable": {"thread_id": str(incident_id)}}
    resume_payload: dict[str, str] = {"decision": decision}
    if via:
        resume_payload["via"] = via
    result = await graph.ainvoke(Command(resume=resume_payload), config=config)
    snapshot = await graph.aget_state(config)
    interrupted = bool(snapshot and snapshot.tasks and any(getattr(t, "interrupts", None) for t in snapshot.tasks))
    return {
        "incident_id": str(incident_id),
        "status": result.get("status"),
        "approval_status": result.get("approval_status"),
        "interrupted": interrupted,
        "verification_result": result.get("verification_result"),
    }
