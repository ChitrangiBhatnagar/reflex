"""Pathologist — root-cause diagnosis with cited evidence."""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

from app.db.models import Incident
from app.db.session import SessionLocal
from app.events import set_incident_status, write_agent_event
from app.llm_client import chat_json_async, strip_llm_meta
from app.memory import search_similar
from app.state import ReflexState


def _heuristic_diagnosis(signals: list[dict[str, Any]], similar: list[dict[str, Any]]) -> dict[str, Any]:
    # Prefer service with chaos faults or highest |z| on latency.
    ranked = sorted(
        signals,
        key=lambda s: (
            1 if s.get("chaos_faults") else 0,
            abs(float(s.get("z_score") or 0)),
            float(s.get("value") or 0),
        ),
        reverse=True,
    )
    top = ranked[0] if ranked else {"service": "unknown", "metric": "unknown"}
    service = top.get("service", "unknown")
    faults = top.get("chaos_faults") or []
    fault_type = faults[0]["fault_type"] if faults else "degradation"
    signature = f"{service.replace('-', '_')}_{fault_type}"
    evidence = [
        {
            "type": "metric",
            "service": service,
            "metric": top.get("metric"),
            "value": top.get("value"),
            "z_score": top.get("z_score"),
        }
    ]
    if faults:
        evidence.append({"type": "chaos_fault", "fault": faults[0]})
    if similar:
        evidence.append(
            {
                "type": "historical_incident",
                "incident_id": (similar[0].get("payload") or {}).get("incident_id"),
                "score": similar[0].get("score"),
            }
        )
    return {
        "root_cause": f"{service} {fault_type}",
        "root_cause_signature": signature,
        "service": service,
        "confidence": 0.82 if faults else 0.7,
        "evidence": evidence,
        "alternatives": [
            {"root_cause": f"{s.get('service')} secondary symptom", "confidence": 0.3}
            for s in ranked[1:3]
        ],
        "summary": f"Primary fault attributed to {service} ({fault_type}) with cited metrics/chaos evidence.",
    }


async def pathologist(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    signals = state.get("correlated_signals") or state.get("raw_signals") or []
    text = " ".join(f"{s.get('service')} {s.get('metric')} {s.get('value')}" for s in signals[:8])
    similar = await asyncio.to_thread(search_similar, text or "unknown incident", limit=3)
    fallback = _heuristic_diagnosis(signals, similar)

    llm_raw = await chat_json_async(
        system=(
            "You are an SRE pathologist. Every diagnosis MUST cite evidence. "
            "Return JSON with root_cause, root_cause_signature, service (the blamed topology "
            "node id, e.g. payments-svc), confidence, evidence(list), alternatives(list), summary."
        ),
        user=f"signals={signals[:15]}\nsimilar={similar}\nReject ungrounded claims.",
        fallback=fallback,
    )
    llm, llm_meta = strip_llm_meta(dict(llm_raw))
    evidence = llm.get("evidence") or []
    if not evidence:
        llm = fallback
        evidence = fallback["evidence"]

    diagnosis = {
        "root_cause": llm.get("root_cause"),
        "root_cause_signature": llm.get("root_cause_signature"),
        "service": llm.get("service") or fallback.get("service"),
        "confidence": float(llm.get("confidence") or 0.7),
        "evidence": evidence,
        "alternatives": llm.get("alternatives") or [],
        "summary": llm.get("summary") or fallback["summary"],
    }

    await write_agent_event(
        incident_id=incident_id,
        agent_name="pathologist",
        step_type="diagnosis",
        input_summary={"signal_count": len(signals), "similar_count": len(similar)},
        output=diagnosis,
        reasoning=diagnosis["summary"],
        confidence=diagnosis["confidence"],
        evidence={"items": evidence, "llm": llm_meta},
    )

    if incident_id:
        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, "planning")
            inc = await session.get(Incident, UUID(str(incident_id)))
            if inc:
                inc.root_cause_signature = diagnosis["root_cause_signature"]
                inc.root_cause_summary = diagnosis["summary"]
                await session.commit()

    return {"diagnosis": diagnosis, "status": "planning"}
