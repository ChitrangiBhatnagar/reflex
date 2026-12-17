"""Start / resume Reflex LangGraph runs."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from langgraph.types import Command

from app.background import spawn_background
from app.db.models import Incident, Signal
from app.db.session import SessionLocal
from app.events import publish_event, set_incident_status
from app.graph import get_graph
from app.topology import SERVICE_TOPOLOGY

logger = logging.getLogger(__name__)

# MAX_RETRIES: max replan cycles after a failed verification (not counting the first medic attempt).
# retries=0 is the first auditor failure; graph routes to strategist while retries < MAX_RETRIES.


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


async def mark_incident_failed(incident_id: str | UUID, *, error: str) -> None:
    async with SessionLocal() as session:
        await set_incident_status(session, str(incident_id), "failed")
    await publish_event(
        "incident_status",
        {"incident_id": str(incident_id), "status": "failed", "error": error},
    )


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
        "max_retries": int(os.getenv("MAX_RETRIES", "2")),
        "excluded_actions": [],
        "scenario_id": scenario_id,
        "pending_approval": None,
        "incident_formed": True,
        "status": "detected",
    }
    try:
        result = await graph.ainvoke(initial, config=config)
    except Exception as exc:  # noqa: BLE001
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
        logger.exception("graph run failed for incident %s", incident.id)
        await mark_incident_failed(incident.id, error=str(exc))
        raise

    interrupted = False
    snapshot = await graph.aget_state(config)
    if snapshot and snapshot.tasks:
        for task in snapshot.tasks:
            if getattr(task, "interrupts", None):
                interrupted = True
                break
    if snapshot and getattr(snapshot, "interrupts", None):
        interrupted = True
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


def schedule_incident_graph(**kwargs: Any) -> None:
    async def _run() -> None:
        try:
            await start_incident_graph(**kwargs)
        except Exception:
            logger.exception("background graph run failed")

    spawn_background(_run(), name="incident-graph")


async def resume_incident_graph(
    incident_id: str | UUID,
    decision: str,
    *,
    via: str | None = None,
) -> dict[str, Any]:
    from app.grace import cancel_approval_timeout, clear_approval_deadline

    cancel_approval_timeout(str(incident_id))
    await clear_approval_deadline(str(incident_id))

    graph = await get_graph()
    config = {"configurable": {"thread_id": str(incident_id)}}
    resume_payload: dict[str, str] = {"decision": decision}
    if via:
        resume_payload["via"] = via
    try:
        result = await graph.ainvoke(Command(resume=resume_payload), config=config)
    except Exception as exc:  # noqa: BLE001
        logger.exception("resume failed for incident %s", incident_id)
        await mark_incident_failed(incident_id, error=str(exc))
        raise
    snapshot = await graph.aget_state(config)
    interrupted = bool(
        snapshot and snapshot.tasks and any(getattr(t, "interrupts", None) for t in snapshot.tasks)
    )
    return {
        "incident_id": str(incident_id),
        "status": result.get("status"),
        "approval_status": result.get("approval_status"),
        "interrupted": interrupted,
        "verification_result": result.get("verification_result"),
    }
