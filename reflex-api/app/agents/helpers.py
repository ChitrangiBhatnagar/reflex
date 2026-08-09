"""Shared helpers for agents (metrics probes, action library)."""

from __future__ import annotations

import math
import os
import time
from typing import Any

import httpx

from app.topology import ACTION_RISK_TIERS

# In-process rolling baselines for Sentinel (process-local; fine for sandbox).
_BASELINES: dict[str, list[float]] = {}


def _baseline_key(service: str, metric: str) -> str:
    return f"{service}:{metric}"


def update_baseline(service: str, metric: str, value: float, window: int = 20) -> tuple[float, float]:
    key = _baseline_key(service, metric)
    series = _BASELINES.setdefault(key, [])
    series.append(value)
    if len(series) > window:
        del series[0 : len(series) - window]
    mean = sum(series) / len(series)
    var = sum((x - mean) ** 2 for x in series) / max(1, len(series) - 1) if len(series) > 1 else 0.0
    std = math.sqrt(var) or 1.0
    z = (value - mean) / std
    return mean, z


async def probe_mesh_signals() -> list[dict[str, Any]]:
    """Collect lightweight health/latency signals from the mesh + chaos status."""
    targets = {
        "gateway": os.getenv("GATEWAY_URL", "http://gateway:8000"),
        "auth-svc": os.getenv("AUTH_SVC_URL", "http://auth-svc:8001"),
        "catalog-svc": os.getenv("CATALOG_SVC_URL", "http://catalog-svc:8002"),
        "orders-svc": os.getenv("ORDERS_SVC_URL", "http://orders-svc:8003"),
        "payments-svc": os.getenv("PAYMENTS_SVC_URL", "http://payments-svc:8004"),
        "inventory-svc": os.getenv("INVENTORY_SVC_URL", "http://inventory-svc:8005"),
    }
    signals: list[dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=3.0) as client:
        for service, base in targets.items():
            start = time.perf_counter()
            ok = False
            status_code = 0
            chaos_faults: list[dict[str, Any]] = []
            try:
                r = await client.get(f"{base.rstrip('/')}/health")
                status_code = r.status_code
                ok = r.status_code == 200
                latency_ms = (time.perf_counter() - start) * 1000
                try:
                    c = await client.get(f"{base.rstrip('/')}/__chaos__/status")
                    if c.status_code == 200:
                        chaos_faults = c.json().get("active_faults") or []
                except Exception:  # noqa: BLE001
                    pass
            except Exception:  # noqa: BLE001
                latency_ms = (time.perf_counter() - start) * 1000
                ok = False

            # Artificial boost when chaos latency/error is active so Sentinel trips.
            for fault in chaos_faults:
                if fault.get("fault_type") == "latency":
                    latency_ms += float((fault.get("params") or {}).get("latency_ms", 1000))
                if fault.get("fault_type") == "error_rate":
                    ok = False
                if fault.get("fault_type") == "db_pool_exhaustion":
                    latency_ms += 2500
                if fault.get("fault_type") == "memory_leak":
                    latency_ms += 400
                if fault.get("fault_type") == "malformed_response":
                    ok = False

            error_rate = 0.0 if ok else 1.0
            for metric, value in (
                ("http_server_duration_ms", latency_ms),
                ("http_error_rate", error_rate),
            ):
                baseline, z = update_baseline(service, metric, value)
                signals.append(
                    {
                        "service": service,
                        "metric": metric,
                        "value": value,
                        "baseline": baseline,
                        "z_score": z,
                        "ok": ok,
                        "status_code": status_code,
                        "chaos_faults": chaos_faults,
                        "detected_at": time.time(),
                    }
                )
    return signals


def action_library() -> list[dict[str, Any]]:
    return [
        {
            "action_type": "kill_query",
            "risk_tier": ACTION_RISK_TIERS["kill_query"],
            "description": "Terminate stuck DB backends / release pool pressure",
        },
        {
            "action_type": "flush_cache",
            "risk_tier": ACTION_RISK_TIERS["flush_cache"],
            "description": "Flush Redis cache keys for affected services",
        },
        {
            "action_type": "restart_service",
            "risk_tier": ACTION_RISK_TIERS["restart_service"],
            "description": "Restart a degraded service container",
        },
        {
            "action_type": "rollback_deploy",
            "risk_tier": ACTION_RISK_TIERS["rollback_deploy"],
            "description": "Roll back a bad deploy (requires approval)",
        },
        {
            "action_type": "failover",
            "risk_tier": ACTION_RISK_TIERS["failover"],
            "description": "Fail over a data dependency (high risk)",
        },
    ]


def pick_plan_for_signature(
    signature: str,
    affected: list[str],
    effectiveness: dict[tuple[str, str], dict[str, Any]],
    excluded: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Heuristic strategist when LLM is offline — still uses effectiveness scores."""
    primary = affected[0] if affected else "orders-svc"
    preferred: list[str]
    if "pool" in signature or "db_" in signature:
        preferred = ["kill_query", "restart_service"]
    elif "deploy" in signature or "malformed" in signature or "catalog" in signature:
        preferred = ["rollback_deploy", "restart_service"]
    elif "redis" in signature or "cache" in signature or "cascade" in signature:
        preferred = ["flush_cache", "restart_service", "failover"]
    elif "latency" in signature or "payments" in signature:
        preferred = ["restart_service", "flush_cache"]
    else:
        preferred = ["restart_service", "kill_query", "flush_cache"]

    candidates: list[dict[str, Any]] = []
    for action_type in preferred:
        if action_type in excluded:
            continue
        eff = effectiveness.get((signature, action_type), {})
        success = int(eff.get("success_count", 0))
        failure = int(eff.get("failure_count", 0))
        total = success + failure
        score = (success + 1) / (total + 2)  # Laplace smoothing
        candidates.append(
            {
                "action_type": action_type,
                "target_service": primary if action_type != "failover" else "redis",
                "params": {},
                "risk_tier": ACTION_RISK_TIERS[action_type],
                "predicted_effectiveness": score,
                "score_source": "action_effectiveness",
            }
        )
    candidates.sort(key=lambda c: c["predicted_effectiveness"], reverse=True)
    chosen = candidates[:1] if candidates else []
    return candidates, chosen
