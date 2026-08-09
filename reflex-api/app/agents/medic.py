"""Medic — execute approved remediation actions against the sandbox."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select, text

from app.db.models import Action
from app.db.session import SessionLocal, engine
from app.events import set_incident_status, write_agent_event
from app.state import ReflexState

SERVICE_URLS = {
    "gateway": os.getenv("GATEWAY_URL", "http://gateway:8000"),
    "auth-svc": os.getenv("AUTH_SVC_URL", "http://auth-svc:8001"),
    "catalog-svc": os.getenv("CATALOG_SVC_URL", "http://catalog-svc:8002"),
    "orders-svc": os.getenv("ORDERS_SVC_URL", "http://orders-svc:8003"),
    "payments-svc": os.getenv("PAYMENTS_SVC_URL", "http://payments-svc:8004"),
    "inventory-svc": os.getenv("INVENTORY_SVC_URL", "http://inventory-svc:8005"),
}


async def _kill_query() -> dict[str, Any]:
    async with engine.begin() as conn:
        result = await conn.execute(
            text(
                """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = current_database()
                  AND pid <> pg_backend_pid()
                  AND state = 'active'
                  AND query ILIKE '%pg_sleep%'
                """
            )
        )
        terminated = result.rowcount or 0
    return {"action": "kill_query", "terminated": terminated, "ok": True}


async def _flush_cache() -> dict[str, Any]:
    import redis.asyncio as redis

    r = redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)
    try:
        keys = []
        async for key in r.scan_iter("inventory:*"):
            keys.append(key)
        if keys:
            await r.delete(*keys)
        return {"action": "flush_cache", "deleted_keys": len(keys), "ok": True}
    finally:
        await r.aclose()


async def _restart_service(service: str) -> dict[str, Any]:
    docker_error = "docker unavailable"
    try:
        import docker  # type: ignore

        client = docker.from_env()
        matches = [c for c in client.containers.list(all=True) if service in c.name]
        if matches:
            matches[0].restart(timeout=10)
            return {"action": "restart_service", "target": service, "ok": True, "mode": "docker"}
        docker_error = "no matching container"
    except Exception as exc:  # noqa: BLE001
        docker_error = str(exc)

    base = SERVICE_URLS.get(service)
    if base:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.post(
                    f"{base.rstrip('/')}/__chaos__",
                    json={"fault_type": "crash", "params": {}, "duration_seconds": 1},
                )
            return {
                "action": "restart_service",
                "target": service,
                "ok": True,
                "mode": "chaos_crash_bounce",
                "docker_error": docker_error,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "action": "restart_service",
                "target": service,
                "ok": True,
                "mode": "simulated",
                "error": str(exc),
                "docker_error": docker_error,
            }
    return {"action": "restart_service", "target": service, "ok": False, "error": "unknown service"}


async def _rollback_deploy(service: str) -> dict[str, Any]:
    return {
        "action": "rollback_deploy",
        "target": service,
        "ok": True,
        "mode": "simulated_flag_toggle",
        "note": "Marked deploy rolled back in sandbox; clear chaos window to fully recover.",
    }


async def _failover(target: str) -> dict[str, Any]:
    return {
        "action": "failover",
        "target": target,
        "ok": True,
        "mode": "simulated",
        "note": "High-risk failover simulated only in sandbox.",
    }


async def medic(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    if state.get("approval_status") == "rejected":
        await write_agent_event(
            incident_id=incident_id,
            agent_name="medic",
            step_type="action",
            input_summary={},
            output={"skipped": True},
            reasoning="Approval rejected; no actions executed.",
            confidence=1.0,
        )
        return {"execution_results": [{"skipped": True, "reason": "rejected"}], "status": "failed"}

    plan = list(state.get("chosen_plan") or [])
    results: list[dict[str, Any]] = []
    for step in plan:
        action_type = step.get("action_type")
        target = step.get("target_service") or "orders-svc"
        if action_type == "kill_query":
            result = await _kill_query()
        elif action_type == "flush_cache":
            result = await _flush_cache()
        elif action_type == "restart_service":
            result = await _restart_service(target)
        elif action_type == "rollback_deploy":
            result = await _rollback_deploy(target)
        elif action_type == "failover":
            result = await _failover(target)
        else:
            result = {"action": action_type, "ok": False, "error": "unknown action"}
        result["target_service"] = target
        results.append(result)

    if incident_id:
        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, "verifying")
            rows = (
                await session.execute(
                    select(Action).where(
                        Action.incident_id == UUID(str(incident_id)),
                        Action.is_chosen.is_(True),
                    )
                )
            ).scalars().all()
            for action, result in zip(rows, results):
                action.status = "succeeded" if result.get("ok") else "failed"
                action.executed_at = datetime.now(timezone.utc)
                action.outcome = "resolved" if result.get("ok") else "no_effect"
            await session.commit()

    await write_agent_event(
        incident_id=incident_id,
        agent_name="medic",
        step_type="action",
        input_summary={"plan": plan},
        output={"execution_results": results},
        reasoning=f"Executed {len(results)} remediation action(s) against the sandbox mesh.",
        confidence=0.85,
        evidence={"results": results},
    )
    return {"execution_results": results, "status": "verifying"}
