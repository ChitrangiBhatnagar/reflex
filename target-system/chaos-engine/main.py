"""Chaos engine — Game Day scenarios and fault fan-out."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

SERVICE_NAME = os.getenv("SERVICE_NAME", "chaos-engine")
PORT = int(os.getenv("PORT", "8100"))
PHASE = 2

SERVICE_URLS = {
    "gateway": os.getenv("GATEWAY_URL", "http://gateway:8000"),
    "auth-svc": os.getenv("AUTH_SVC_URL", "http://auth-svc:8001"),
    "catalog-svc": os.getenv("CATALOG_SVC_URL", "http://catalog-svc:8002"),
    "orders-svc": os.getenv("ORDERS_SVC_URL", "http://orders-svc:8003"),
    "payments-svc": os.getenv("PAYMENTS_SVC_URL", "http://payments-svc:8004"),
    "inventory-svc": os.getenv("INVENTORY_SVC_URL", "http://inventory-svc:8005"),
}
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

SCENARIOS_PATH = Path(__file__).with_name("scenarios.json")
with SCENARIOS_PATH.open(encoding="utf-8") as f:
    SCENARIOS: list[dict[str, Any]] = json.load(f)
SCENARIO_BY_ID = {s["id"]: s for s in SCENARIOS}

app = FastAPI(title=f"Reflex target: {SERVICE_NAME}")


class ManualInject(BaseModel):
    service: str
    fault_type: str
    params: dict[str, Any] = Field(default_factory=dict)
    duration_seconds: int = 30


class ScenarioInject(BaseModel):
    scenario_id: str


class RemediateRequest(BaseModel):
    action_type: str
    target_service: str
    params: dict[str, Any] = Field(default_factory=dict)


def _find_compose_container(service: str):
    """Match a running compose container for the given mesh service id."""
    import docker  # type: ignore

    client = docker.from_env()
    project = os.getenv("COMPOSE_PROJECT_NAME", "reflex").lower()
    candidates = [
        c
        for c in client.containers.list(all=True)
        if service in c.name and project in c.name.lower()
    ]
    if not candidates:
        candidates = [c for c in client.containers.list(all=True) if service in c.name]
    return candidates[0] if candidates else None


async def _clear_service_chaos(service: str) -> dict[str, Any]:
    if service == "redis":
        return {"target": "redis", "ok": True, "note": "redis has no chaos endpoint"}
    base = SERVICE_URLS.get(service)
    if not base:
        return {"target": service, "ok": False, "error": "unknown service"}
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.post(f"{base.rstrip('/')}/__chaos__/clear")
        try:
            body = r.json()
        except Exception:  # noqa: BLE001
            body = {"raw": r.text}
        return {"target": service, "status_code": r.status_code, "response": body, "ok": r.status_code < 400}


async def _restart_service(service: str) -> dict[str, Any]:
    if service == "redis":
        return await _crash_redis()

    docker_error = "docker unavailable"
    try:
        container = _find_compose_container(service)
        if container:
            container.restart(timeout=15)
            return {
                "action": "restart_service",
                "target": service,
                "ok": True,
                "mode": "docker",
                "container": container.name,
            }
        docker_error = "no matching container"
    except Exception as exc:  # noqa: BLE001
        docker_error = str(exc)

    cleared = await _clear_service_chaos(service)
    base = SERVICE_URLS.get(service)
    if base:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(
                    f"{base.rstrip('/')}/__chaos__",
                    json={"fault_type": "crash", "params": {}, "duration_seconds": 1},
                )
            return {
                "action": "restart_service",
                "target": service,
                "ok": True,
                "mode": "chaos_crash_bounce",
                "cleared": cleared,
                "docker_error": docker_error,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "action": "restart_service",
                "target": service,
                "ok": False,
                "error": str(exc),
                "docker_error": docker_error,
                "cleared": cleared,
            }
    return {
        "action": "restart_service",
        "target": service,
        "ok": False,
        "error": "unknown service",
        "docker_error": docker_error,
    }


async def _rollback_deploy(service: str) -> dict[str, Any]:
    cleared = await _clear_service_chaos(service)
    return {
        "action": "rollback_deploy",
        "target": service,
        "ok": cleared.get("ok", True),
        "mode": "clear_chaos_faults",
        "cleared": cleared,
        "note": "Cleared active chaos faults to simulate deploy rollback in sandbox.",
    }


@app.post("/remediate")
async def remediate(body: RemediateRequest) -> dict[str, Any]:
    """Execute sandbox remediation (Docker restart or chaos clear). Used by Medic."""
    action = body.action_type
    target = body.target_service
    if action == "restart_service":
        result = await _restart_service(target)
    elif action == "rollback_deploy":
        result = await _rollback_deploy(target)
    elif action == "clear_chaos":
        result = await _clear_service_chaos(target)
    else:
        raise HTTPException(status_code=400, detail=f"unsupported remediate action: {action}")
    return {"ok": bool(result.get("ok")), "result": result}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": SERVICE_NAME, "phase": PHASE, "scenarios": len(SCENARIOS)}


@app.get("/scenarios")
def list_scenarios() -> dict[str, Any]:
    return {
        "scenarios": [
            {"id": s["id"], "name": s["name"], "description": s["description"]}
            for s in SCENARIOS
        ]
    }


@app.get("/scenarios/{scenario_id}")
def get_scenario(scenario_id: str) -> dict[str, Any]:
    scenario = SCENARIO_BY_ID.get(scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="unknown scenario")
    return scenario


async def _inject_service(
    service: str,
    fault_type: str,
    params: dict[str, Any],
    duration_seconds: int,
) -> dict[str, Any]:
    if service == "redis":
        return await _crash_redis()

    base = SERVICE_URLS.get(service)
    if not base:
        raise HTTPException(status_code=400, detail=f"unknown service: {service}")

    payload = {
        "fault_type": fault_type,
        "params": params,
        "duration_seconds": duration_seconds,
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.post(f"{base.rstrip('/')}/__chaos__", json=payload)
        try:
            body = r.json()
        except Exception:  # noqa: BLE001
            body = {"raw": r.text}
        return {"target": service, "status_code": r.status_code, "response": body}


async def _crash_redis() -> dict[str, Any]:
    """SHUTDOWN Redis; compose restart policy brings it back."""
    try:
        import redis.asyncio as redis
    except ImportError as exc:
        raise HTTPException(status_code=500, detail="redis client missing") from exc

    client = redis.from_url(REDIS_URL, decode_responses=True)
    try:
        # NOSAVE avoids disk flush delay; connection will drop.
        await client.execute_command("SHUTDOWN", "NOSAVE")
    except Exception as exc:  # noqa: BLE001
        # Connection drop is expected after SHUTDOWN.
        return {
            "target": "redis",
            "fault_type": "crash",
            "ok": True,
            "note": f"shutdown issued ({exc.__class__.__name__})",
        }
    finally:
        try:
            await client.aclose()
        except Exception:  # noqa: BLE001
            pass
    return {"target": "redis", "fault_type": "crash", "ok": True}


@app.post("/inject")
async def inject(body: dict[str, Any]) -> dict[str, Any]:
    """Accept either {scenario_id} or {service, fault_type, ...}."""
    if "scenario_id" in body:
        scenario_id = body["scenario_id"]
        scenario = SCENARIO_BY_ID.get(scenario_id)
        if not scenario:
            raise HTTPException(status_code=404, detail="unknown scenario")
        results = []
        for step in scenario["steps"]:
            results.append(
                await _inject_service(
                    step["target"],
                    step["fault_type"],
                    step.get("params") or {},
                    int(step.get("duration_seconds", 30)),
                )
            )
        return {"ok": True, "scenario_id": scenario_id, "results": results}

    manual = ManualInject.model_validate(body)
    result = await _inject_service(
        manual.service,
        manual.fault_type,
        manual.params,
        manual.duration_seconds,
    )
    return {"ok": True, "results": [result]}
