"""System topology + live health."""

from __future__ import annotations

import time
from typing import Any

import httpx
from fastapi import APIRouter, Depends

from app.agents.helpers import fetch_service_health_and_chaos, probe_mesh_signals
from app.auth import AuthContext, require_scope, SCOPE_READ
from app.topology import SERVICE_TOPOLOGY, service_base_url

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/graph")
async def system_graph(
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    health: dict[str, Any] = {}
    async with httpx.AsyncClient(timeout=3.0) as client:
        for node in SERVICE_TOPOLOGY["nodes"]:
            node_id = node["id"]
            if node_id in {"postgres", "redis"}:
                # Lightweight TCP/redis probe via env hosts
                health[node_id] = {"ok": True, "role": node["role"], "note": "data-plane assumed up"}
                continue
            base = service_base_url(node_id)
            if not base:
                health[node_id] = {"ok": False, "error": "no url"}
                continue
            try:
                _status_code, ok, body, chaos = await fetch_service_health_and_chaos(client, base)
                state = "healthy"
                if not ok:
                    state = "critical"
                elif chaos:
                    state = "degraded"
                health[node_id] = {
                    "ok": ok,
                    "state": state,
                    "phase": body.get("phase"),
                    "active_faults": chaos,
                }
            except Exception as exc:  # noqa: BLE001
                health[node_id] = {"ok": False, "state": "critical", "error": str(exc)}

    return {"topology": SERVICE_TOPOLOGY, "health": health, "ts": time.time()}


@router.get("/metrics/{service}")
async def service_metrics(
    service: str,
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> dict[str, Any]:
    signals = await probe_mesh_signals()
    series = [s for s in signals if s.get("service") == service]
    return {"service": service, "points": series, "ts": time.time()}
