"""Shared helpers for agents (metrics probes, action library)."""

from __future__ import annotations

import math
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from app.topology import ACTION_RISK_TIERS, SERVICE_TOPOLOGY, mesh_http_service_targets, service_base_url

# Business HTTP paths probed for real errors (not /health, not chaos status).
MESH_TRAFFIC_PATHS: dict[str, str] = {
    "catalog-svc": "/products",
}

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


async def fetch_service_health_and_chaos(
    client: httpx.AsyncClient, base: str
) -> tuple[int, bool, dict[str, Any], list[dict[str, Any]]]:
    """GET /health and /__chaos__/status for one mesh service base URL."""
    status_code = 0
    ok = False
    body: dict[str, Any] = {}
    chaos_faults: list[dict[str, Any]] = []
    try:
        r = await client.get(f"{base.rstrip('/')}/health")
        status_code = r.status_code
        ok = r.status_code == 200
        if r.headers.get("content-type", "").startswith("application/json"):
            body = r.json()
        try:
            c = await client.get(f"{base.rstrip('/')}/__chaos__/status")
            if c.status_code == 200:
                chaos_faults = c.json().get("active_faults") or []
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001
        ok = False
    return status_code, ok, body, chaos_faults


async def probe_mesh_signals() -> list[dict[str, Any]]:
    """Collect lightweight health/latency signals from the mesh + chaos status."""
    targets = mesh_http_service_targets()
    signals: list[dict[str, Any]] = []
    detected_at = datetime.now(timezone.utc).isoformat()
    async with httpx.AsyncClient(timeout=3.0) as client:
        for service, base in targets.items():
            start = time.perf_counter()
            status_code, ok, _body, chaos_faults = await fetch_service_health_and_chaos(client, base)
            latency_ms = (time.perf_counter() - start) * 1000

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
                        "source": "health",
                        "detected_at": detected_at,
                    }
                )
            traffic = await probe_service_traffic(client, service, base, detected_at)
            signals.extend(traffic)
    return signals


async def probe_service_traffic(
    client: httpx.AsyncClient,
    service: str,
    base: str,
    detected_at: str,
) -> list[dict[str, Any]]:
    """Hit a real business endpoint. Chaos status is not consulted."""
    path = MESH_TRAFFIC_PATHS.get(service)
    if not path:
        return []
    status_code = 0
    ok = False
    excerpt = ""
    start = time.perf_counter()
    try:
        r = await client.get(f"{base.rstrip('/')}{path}")
        status_code = r.status_code
        ok = r.status_code < 400
        excerpt = (r.text or "")[:400]
    except Exception as exc:  # noqa: BLE001
        excerpt = str(exc)[:400]
        ok = False
    latency_ms = (time.perf_counter() - start) * 1000
    value = 0.0 if ok else 1.0
    baseline, z = update_baseline(service, "http_traffic_error", value)
    return [
        {
            "service": service,
            "metric": "http_traffic_error",
            "value": value,
            "baseline": baseline,
            "z_score": z,
            "ok": ok,
            "status_code": status_code,
            "path": path,
            "body_excerpt": excerpt,
            "latency_ms": latency_ms,
            "chaos_faults": [],
            "source": "http",
            "detected_at": detected_at,
        }
    ]


async def probe_http_error_signals() -> list[dict[str, Any]]:
    """Only real business-HTTP failures. Ignores chaos status."""
    detected_at = datetime.now(timezone.utc).isoformat()
    out: list[dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=3.0) as client:
        for service, path in MESH_TRAFFIC_PATHS.items():
            base = service_base_url(service)
            if not base:
                continue
            rows = await probe_service_traffic(client, service, base, detected_at)
            out.extend([s for s in rows if s.get("ok") is False])
    return out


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
        {
            "action_type": "apply_code_patch",
            "risk_tier": ACTION_RISK_TIERS["apply_code_patch"],
            "description": "Propose a source patch, run tests, and open a GitHub PR after approval",
        },
    ]


def topology_service_ids() -> list[str]:
    return [n["id"] for n in SERVICE_TOPOLOGY.get("nodes", []) if n.get("id")]


def target_service_from_signature(
    signature: str,
    affected: list[str] | None = None,
    diagnosed_service: str | None = None,
) -> str:
    """Prefer the diagnosed service over blast-radius order (often alphabetical)."""
    allowed = set(topology_service_ids())
    if diagnosed_service and diagnosed_service in allowed:
        return diagnosed_service
    sig = (signature or "").strip().lower()
    for node_id in sorted(allowed, key=len, reverse=True):
        token = node_id.replace("-", "_")
        if sig == token or sig.startswith(f"{token}_"):
            return node_id
    for svc in affected or []:
        if svc in allowed:
            return svc
    return "orders-svc"


def pick_plan_for_signature(
    signature: str,
    affected: list[str],
    effectiveness: dict[tuple[str, str], dict[str, Any]],
    excluded: list[str],
    diagnosed_service: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Heuristic strategist when LLM is offline — still uses effectiveness scores."""
    primary = target_service_from_signature(
        signature, affected, diagnosed_service=diagnosed_service
    )
    preferred: list[str]
    if "http_error" in signature or "code_bug" in signature:
        preferred = ["apply_code_patch"]
    elif "pool" in signature or "db_" in signature:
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
