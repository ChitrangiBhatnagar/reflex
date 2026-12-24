"""Seed Postgres + Qdrant with a resolved demo incident (idempotent)."""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

# Allow `python -m scripts.seed` and `python scripts/seed.py` from /app
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# ruff: noqa: E402
from sqlalchemy import func, select

from app.db.init import init_db
from app.db.models import (
    Action,
    ActionEffectiveness,
    AgentEvent,
    Approval,
    Incident,
    Signal,
)
from app.db.session import SessionLocal
from app.memory import ensure_incident_memory_collection, upsert_incident_memory

SEED_INCIDENT_ID = UUID("11111111-1111-1111-1111-111111111111")
SEED_EMBEDDING_TEXT = (
    "payments latency cascade; orders timeouts; "
    "payments-svc p99 latency spiked; orders-svc timed out waiting on charge calls"
)


def upsert_seed_memory(created_at: datetime | None = None) -> dict:
    """Write (or repair) the demo incident point in Qdrant."""
    return upsert_incident_memory(
        incident_id=SEED_INCIDENT_ID,
        embedding_text=SEED_EMBEDDING_TEXT,
        root_cause_signature="payments_svc_latency_cascade",
        affected_services=["payments-svc", "orders-svc"],
        action_taken="restart_service",
        outcome="resolved",
        severity="high",
        resolved_in_ms=360_000,
        created_at=created_at,
    )


async def seed() -> dict:
    await init_db()
    ensure_incident_memory_collection()

    async with SessionLocal() as session:
        existing = await session.get(Incident, SEED_INCIDENT_ID)
        if existing:
            upsert_seed_memory(existing.resolved_at)
            return {
                "seeded": False,
                "reason": "seed incident already present",
                "incident_id": str(SEED_INCIDENT_ID),
                "memory_repaired": True,
            }

        now = datetime.now(timezone.utc)
        detected = now - timedelta(minutes=8)
        resolved = now - timedelta(minutes=2)

        incident = Incident(
            id=SEED_INCIDENT_ID,
            created_at=detected,
            resolved_at=resolved,
            status="resolved",
            severity="high",
            affected_services=["payments-svc", "orders-svc"],
            root_cause_signature="payments_svc_latency_cascade",
            root_cause_summary=(
                "payments-svc p99 latency spiked; orders-svc timed out waiting on charge calls"
            ),
            time_to_detect_ms=12_000,
            time_to_resolve_ms=360_000,
            scenario_id="payments_latency_spike",
        )
        session.add(incident)

        session.add_all(
            [
                Signal(
                    service="payments-svc",
                    metric="http_server_duration_p99_ms",
                    value=3200.0,
                    baseline=180.0,
                    z_score=8.4,
                    detected_at=detected,
                    incident_id=SEED_INCIDENT_ID,
                ),
                Signal(
                    service="orders-svc",
                    metric="http_client_error_rate",
                    value=0.42,
                    baseline=0.02,
                    z_score=6.1,
                    detected_at=detected + timedelta(seconds=5),
                    incident_id=SEED_INCIDENT_ID,
                ),
            ]
        )

        session.add_all(
            [
                AgentEvent(
                    incident_id=SEED_INCIDENT_ID,
                    agent_name="sentinel",
                    step_type="signal",
                    input_summary={"window_seconds": 60},
                    output={"signals": 2},
                    reasoning="p99 latency on payments-svc exceeded rolling baseline (z=8.4).",
                    confidence=0.93,
                    evidence={"metrics": ["payments-svc:http_server_duration_p99_ms"]},
                    created_at=detected,
                ),
                AgentEvent(
                    incident_id=SEED_INCIDENT_ID,
                    agent_name="correlator",
                    step_type="correlation",
                    input_summary={"raw_signals": 2},
                    output={"incident_formed": True, "blast_radius": ["orders-svc"]},
                    reasoning="Topology links orders→payments; concurrent errors treated as one incident.",
                    confidence=0.88,
                    evidence={"topology_edge": "orders-svc->payments-svc"},
                    created_at=detected + timedelta(seconds=20),
                ),
                AgentEvent(
                    incident_id=SEED_INCIDENT_ID,
                    agent_name="pathologist",
                    step_type="diagnosis",
                    input_summary={"similar_memories": 0},
                    output={
                        "root_cause": "payments-svc latency",
                        "root_cause_signature": "payments_svc_latency_cascade",
                    },
                    reasoning="Evidence points at payments-svc, not orders-svc as primary fault.",
                    confidence=0.86,
                    evidence={"note": "seed diagnosis — no live traces in Phase 3"},
                    created_at=detected + timedelta(seconds=40),
                ),
                AgentEvent(
                    incident_id=SEED_INCIDENT_ID,
                    agent_name="strategist",
                    step_type="plan",
                    input_summary={"candidates": ["restart_service", "flush_cache"]},
                    output={"chosen": "restart_service"},
                    reasoning="Historical effectiveness favors restart_service for this signature.",
                    confidence=0.8,
                    evidence={"action_effectiveness": {"restart_service": 0.78}},
                    created_at=detected + timedelta(minutes=1),
                ),
                AgentEvent(
                    incident_id=SEED_INCIDENT_ID,
                    agent_name="warden",
                    step_type="approval_request",
                    input_summary={"risk_tier": 1},
                    output={"approval_status": "auto_approved"},
                    reasoning="Tier-1 restart is within autonomous policy.",
                    confidence=1.0,
                    evidence={"policy": "tier1_autonomous"},
                    created_at=detected + timedelta(minutes=1, seconds=5),
                ),
                AgentEvent(
                    incident_id=SEED_INCIDENT_ID,
                    agent_name="medic",
                    step_type="action",
                    input_summary={"action": "restart_service"},
                    output={"result": "restarted"},
                    reasoning="Restarted payments-svc container via compose control plane (seeded).",
                    confidence=0.9,
                    evidence={"target": "payments-svc"},
                    created_at=detected + timedelta(minutes=2),
                ),
                AgentEvent(
                    incident_id=SEED_INCIDENT_ID,
                    agent_name="auditor",
                    step_type="verification",
                    input_summary={"wait_seconds": 30},
                    output={"resolved": True},
                    reasoning="Latency returned near baseline after remediation window.",
                    confidence=0.91,
                    evidence={"payments_p99_ms": 210},
                    created_at=resolved - timedelta(seconds=30),
                ),
                AgentEvent(
                    incident_id=SEED_INCIDENT_ID,
                    agent_name="archivist",
                    step_type="memory_write",
                    input_summary={},
                    output={"qdrant": "upserted"},
                    reasoning="Persisted incident memory embedding for future Pathologist lookups.",
                    confidence=1.0,
                    evidence={"collection": "incident_memory"},
                    created_at=resolved,
                ),
                AgentEvent(
                    incident_id=SEED_INCIDENT_ID,
                    agent_name="tutor",
                    step_type="learning_update",
                    input_summary={},
                    output={"success_count_delta": 1},
                    reasoning="Incremented success for restart_service on payments_svc_latency_cascade.",
                    confidence=1.0,
                    evidence={},
                    created_at=resolved + timedelta(seconds=1),
                ),
            ]
        )

        action = Action(
            incident_id=SEED_INCIDENT_ID,
            action_type="restart_service",
            target_service="payments-svc",
            params={"reason": "latency_spike"},
            risk_tier=1,
            predicted_effectiveness=0.78,
            status="succeeded",
            is_chosen=True,
            executed_at=detected + timedelta(minutes=2),
            outcome="resolved",
        )
        session.add(action)
        await session.flush()

        session.add(
            Approval(
                action_id=action.id,
                requested_at=detected + timedelta(minutes=1, seconds=5),
                decided_at=detected + timedelta(minutes=1, seconds=5),
                decision="auto_approved_grace_period",
                decided_by="warden",
                reasoning_snapshot={"tier": 1, "policy": "autonomous"},
            )
        )

        # Upsert learning row
        existing_eff = await session.get(
            ActionEffectiveness,
            ("payments_svc_latency_cascade", "restart_service"),
        )
        if existing_eff is None:
            session.add(
                ActionEffectiveness(
                    root_cause_signature="payments_svc_latency_cascade",
                    action_type="restart_service",
                    success_count=3,
                    failure_count=1,
                    avg_time_to_resolve_ms=340_000,
                    last_updated=resolved,
                )
            )
            session.add(
                ActionEffectiveness(
                    root_cause_signature="payments_svc_latency_cascade",
                    action_type="flush_cache",
                    success_count=0,
                    failure_count=2,
                    avg_time_to_resolve_ms=None,
                    last_updated=resolved,
                )
            )

        await session.commit()

    upsert_seed_memory(resolved)

    async with SessionLocal() as session:
        incident_count = await session.scalar(select(func.count()).select_from(Incident))
        event_count = await session.scalar(select(func.count()).select_from(AgentEvent))

    return {
        "seeded": True,
        "incident_id": str(SEED_INCIDENT_ID),
        "incidents": incident_count,
        "agent_events": event_count,
        "embedding_provider": os.getenv("EMBEDDING_PROVIDER", "deterministic"),
    }


if __name__ == "__main__":
    result = asyncio.run(seed())
    print(result)
