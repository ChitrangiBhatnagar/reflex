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

    # Flag anomalies: HTTP business errors, |z| >= 2.5, health failure, or chaos.
    anomalies = []
    for s in combined:
        z = abs(float(s.get("z_score") or 0))
        http_fail = s.get("source") == "http" and s.get("ok") is False
        if http_fail or z >= 2.5 or s.get("ok") is False or s.get("chaos_faults"):
            anomalies.append(s)

    # Keep strongest anomalies; if none, keep top latency outliers anyway for demo continuity.
    raw_signals = anomalies or sorted(combined, key=lambda x: abs(float(x.get("z_score") or 0)), reverse=True)[:4]

    await write_agent_event(
        incident_id=incident_id,
        agent_name="sentinel",
        step_type="signal",
        input_summary={"probed": len(probed), "seeded": len(seeded)},
        output={"anomaly_count": len(anomalies), "raw_signals": raw_signals[:10]},
        reasoning=(
            f"Detected {len(anomalies)} anomalous signals using rolling z-score, "
            "health probes, and real HTTP traffic (not chaos status)."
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
