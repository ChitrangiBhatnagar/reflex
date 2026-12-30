"""Start an incident from real HTTP traffic errors (not chaos)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.agents.helpers import probe_http_error_signals
from app.audit import audit_event
from app.auth import AuthContext, require_scope, SCOPE_WRITE
from app.runner import start_incident_graph

router = APIRouter(prefix="/api/detect", tags=["detect"])


@router.post("/scan")
async def scan_http_errors(
    auth: AuthContext = Depends(require_scope(SCOPE_WRITE)),
) -> dict[str, Any]:
    signals = await probe_http_error_signals()
    if not signals:
        return {"ok": False, "incident_id": None, "signals": [], "reason": "no HTTP errors"}
    affected = list(dict.fromkeys(s.get("service") for s in signals if s.get("service")))
    audit_event(
        actor=auth.key_id,
        action="detect.scan",
        resource=",".join(affected) or "mesh",
        detail={"status_codes": [s.get("status_code") for s in signals]},
    )
    result = await start_incident_graph(
        scenario_id="http_error",
        severity="high",
        affected_services=affected or ["unknown"],
        raw_signals=signals,
    )
    if not result.get("incident_id"):
        raise HTTPException(status_code=500, detail="failed to start incident")
    return {"ok": True, **result, "signals": signals}
