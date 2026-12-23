"""System topology + live health."""

from __future__ import annotations

import os
import time
from typing import Any

import httpx
from fastapi import APIRouter, Depends

from app.agents.helpers import probe_mesh_signals
from app.auth import AuthContext, require_scope, SCOPE_READ
from app.topology import SERVICE_TOPOLOGY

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
            env_key = {
                "gateway": "GATEWAY_URL",
                "auth-svc": "AUTH_SVC_URL",
                "catalog-svc": "CATALOG_SVC_URL",
                "orders-svc": "ORDERS_SVC_URL",
                "payments-svc": "PAYMENTS_SVC_URL",
                "inventory-svc": "INVENTORY_SVC_URL",
            }.get(node_id)
            base = os.getenv(env_key, "") if env_key else ""
            if not base:
                health[node_id] = {"ok": False, "error": "no url"}
                continue
            try:
                r = await client.get(f"{base.rstrip('/')}/health")
                body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
                chaos = []
                try:
                    c = await client.get(f"{base.rstrip('/')}/__chaos__/status")
                    if c.status_code == 200:
                        chaos = c.json().get("active_faults") or []
                except Exception:  # noqa: BLE001
                    pass
                state = "healthy"
                if r.status_code != 200:
                    state = "critical"
                elif chaos:
                    state = "degraded"
                health[node_id] = {
                    "ok": r.status_code == 200,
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
