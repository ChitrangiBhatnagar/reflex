"""Sentinel — statistical anomaly detection (no LLM)."""

from __future__ import annotations

from typing import Any

from app.agents.helpers import probe_mesh_signals
from app.db.session import SessionLocal
from app.events import set_incident_status, write_agent_event
from app.state import ReflexState


async def sentinel(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    seeded = state.get("raw_signals") or []
    probed = await probe_mesh_signals()
    combined = list(seeded) + probed

    # Flag anomalies from observed health, traffic, Redis, and z-score. No chaos status.
    anomalies = []
    for s in combined:
        z = abs(float(s.get("z_score") or 0))
        http_fail = s.get("source") == "http" and s.get("ok") is False
        slow = float(s.get("latency_ms") or 0) >= 1000
        malformed = bool(s.get("malformed"))
        if http_fail or z >= 2.5 or s.get("ok") is False or slow or malformed:
            anomalies.append({k: v for k, v in s.items() if k != "chaos_faults"})

    raw_signals = anomalies

    await write_agent_event(
        incident_id=incident_id,
        agent_name="sentinel",
        step_type="signal",
        input_summary={"probed": len(probed), "seeded": len(seeded)},
        output={"anomaly_count": len(anomalies), "raw_signals": raw_signals[:10]},
        reasoning=(
            f"Detected {len(anomalies)} anomalous signals using rolling z-score, "
            "health probes, business HTTP, and Redis ping."
        ),
        confidence=0.9 if anomalies else 0.55,
        evidence={
            "sample": raw_signals[:3],
            "http_errors": [
                {
                    "service": s.get("service"),
                    "path": s.get("path"),
                    "status_code": s.get("status_code"),
                }
                for s in raw_signals
                if s.get("source") == "http" and s.get("ok") is False
            ],
        },
    )
    if incident_id:
        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, "correlating")

    return {"raw_signals": raw_signals, "status": "correlating"}
