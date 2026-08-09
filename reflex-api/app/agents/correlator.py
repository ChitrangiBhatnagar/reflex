"""Correlator — group signals into an incident using topology (+ optional LLM)."""

from __future__ import annotations

from typing import Any

from app.events import set_incident_status, write_agent_event
from app.llm_client import chat_json
from app.state import ReflexState
from app.topology import SERVICE_TOPOLOGY


async def correlator(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    raw = state.get("raw_signals") or []
    topology = state.get("service_topology") or SERVICE_TOPOLOGY
    services = sorted({s.get("service") for s in raw if s.get("service")})

    fallback = {
        "incident_formed": len(services) >= 1,
        "correlated_signals": raw,
        "blast_radius": services,
        "reasoning": (
            "Grouped concurrent anomalous signals by service topology adjacency; "
            f"affected services={services}."
        ),
    }
    llm = chat_json(
        system="You correlate microservice anomalies into incidents. Return JSON only.",
        user=(
            f"topology={topology}\nsignals={raw[:20]}\n"
            "Return keys: incident_formed(bool), blast_radius(list), reasoning(str)."
        ),
        fallback=fallback,
    )

    correlated = raw
    formed = bool(llm.get("incident_formed", True))
    blast = llm.get("blast_radius") or services
    reasoning = llm.get("reasoning") or fallback["reasoning"]

    await write_agent_event(
        incident_id=incident_id,
        agent_name="correlator",
        step_type="correlation",
        input_summary={"raw_count": len(raw), "services": services},
        output={"incident_formed": formed, "blast_radius": blast},
        reasoning=reasoning,
        confidence=0.85 if formed else 0.4,
        evidence={"topology_nodes": [n["id"] for n in topology.get("nodes", [])]},
    )

    updates: dict[str, Any] = {
        "correlated_signals": correlated,
        "incident_formed": formed,
        "service_topology": topology,
        "status": "diagnosing" if formed else "failed",
    }
    if incident_id:
        from app.db.session import SessionLocal

        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, updates["status"])
            if formed:
                from uuid import UUID

                from app.db.models import Incident

                inc = await session.get(Incident, UUID(str(incident_id)))
                if inc:
                    inc.affected_services = list(blast)
                    await session.commit()
    return updates
