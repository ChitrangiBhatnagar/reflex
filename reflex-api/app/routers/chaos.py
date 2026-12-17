"""Chaos proxy + auto-start agent graph."""

from __future__ import annotations

import asyncio
import os
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException

from app.auth import AuthContext, require_scope, SCOPE_CHAOS, SCOPE_READ
from app.audit import audit_event
from app.events import publish_event
from app.runner import start_incident_graph

router = APIRouter(prefix="/api/chaos", tags=["chaos"])

CHAOS_ENGINE_URL = os.getenv("CHAOS_ENGINE_URL", "http://chaos-engine:8100")


@router.get("/scenarios")
async def scenarios(
    auth: AuthContext = Depends(require_scope(SCOPE_READ)),
) -> Any:
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(f"{CHAOS_ENGINE_URL.rstrip('/')}/scenarios")
        if r.status_code != 200:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@router.post("/inject")
async def inject(
    body: dict[str, Any],
    auth: AuthContext = Depends(require_scope(SCOPE_CHAOS)),
) -> dict[str, Any]:
    env = os.getenv("REFLEX_ENV", "sandbox").lower()
    if env == "production":
        raise HTTPException(status_code=403, detail="chaos inject disabled in production")

    audit_event(
        actor=auth.key_id,
        action="chaos.inject",
        resource=body.get("scenario_id") or body.get("service", "manual"),
        detail={"body": body},
    )
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(f"{CHAOS_ENGINE_URL.rstrip('/')}/inject", json=body)
        try:
            payload = r.json()
        except Exception:  # noqa: BLE001
            payload = {"raw": r.text}
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=payload)

    await publish_event("chaos_injected", {"request": body, "result": payload})

    scenario_id = body.get("scenario_id")
    affected = []
    if scenario_id == "payments_latency_spike":
        affected = ["payments-svc", "orders-svc"]
    elif scenario_id == "silent_leak":
        affected = ["inventory-svc"]
    elif scenario_id == "connection_pool_exhaustion":
        affected = ["orders-svc"]
    elif scenario_id == "bad_deploy":
        affected = ["catalog-svc"]
    elif scenario_id == "cascading_failure":
        affected = ["redis", "auth-svc", "orders-svc", "inventory-svc"]
    elif body.get("service"):
        affected = [body["service"]]

    async def _delay_and_run() -> None:
        await asyncio.sleep(1.0)
        await start_incident_graph(
            scenario_id=scenario_id,
            affected_services=affected or ["unknown"],
            severity="high",
        )

    from app.background import spawn_background

    spawn_background(_delay_and_run(), name="chaos-agent-run")
    return {"ok": True, "chaos": payload, "agent_run": "scheduled"}
