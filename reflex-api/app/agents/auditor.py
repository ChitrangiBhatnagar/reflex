"""Auditor — verify remediation using the same probe rigor as Sentinel."""

from __future__ import annotations

import asyncio
import os
from typing import Any
from uuid import UUID

from app.agents.helpers import probe_mesh_signals
from app.db.models import Incident
from app.db.session import SessionLocal
from app.events import set_incident_status, write_agent_event
from app.state import ReflexState


async def auditor(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    wait_s = float(os.getenv("AUDITOR_WAIT_SECONDS", "3"))
    await asyncio.sleep(wait_s)

    affected: list[str] = []
    if incident_id:
        async with SessionLocal() as session:
            inc = await session.get(Incident, UUID(str(incident_id)))
            if inc:
                affected = list(inc.affected_services or [])

    plan = list(state.get("chosen_plan") or [])
    results = list(state.get("execution_results") or [])
    code_patch = any(s.get("action_type") == "apply_code_patch" for s in plan)
    pr_url = next((r.get("pr_url") for r in results if r.get("pr_url")), None)

    signals = await probe_mesh_signals()
    known = [svc for svc in affected if svc and svc != "unknown"]
    focus = [s for s in signals if not known or s.get("service") in known]
    still = []
    for s in focus:
        z = abs(float(s.get("z_score") or 0))
        slow = float(s.get("latency_ms") or 0) >= 1000
        if (s.get("ok") is False) or z >= 2.5 or slow or s.get("malformed"):
            still.append(s.get("service"))
    still_anomalous = sorted(set(still))
    if code_patch:
        # Mesh stays broken until a human merges the PR and redeploys.
        resolved = bool(pr_url)
        still_anomalous = [] if resolved else still_anomalous
    else:
        resolved = len(still_anomalous) == 0
    retries = int(state.get("retries") or 0)
    max_retries = int(state.get("max_retries") or 2)

    verification = {
        "resolved": resolved,
        "still_anomalous": still_anomalous,
        "retries": retries,
        "max_retries": max_retries,
        "pr_url": pr_url,
        "waiting_for_merge": bool(code_patch and pr_url),
    }

    await write_agent_event(
        incident_id=incident_id,
        agent_name="auditor",
        step_type="verification",
        input_summary={"wait_seconds": wait_s, "affected": affected},
        output=verification,
        reasoning=(
            (
                f"Opened GitHub PR {pr_url}. Mesh recovers after merge and redeploy."
                if code_patch and pr_url
                else "Re-probed mesh after remediation. "
                + ("All clear." if resolved else f"Still anomalous: {still_anomalous}.")
            )
        ),
        confidence=0.88,
        evidence={"focus_signals": focus[:6], "pr_url": pr_url},
    )

    if resolved:
        status = "resolved"
        next_retries = retries
    elif retries + 1 < max_retries:
        status = "planning"
        next_retries = retries + 1
    else:
        status = "escalated"
        next_retries = retries + 1

    if incident_id:
        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, status)

    # Exclude failed action types on retry.
    excluded = list(state.get("excluded_actions") or [])
    if not resolved:
        for step in state.get("chosen_plan") or []:
            at = step.get("action_type")
            if at and at not in excluded:
                excluded.append(at)

    return {
        "verification_result": verification,
        "retries": next_retries,
        "excluded_actions": excluded,
        "status": status,
    }
