"""Shared helpers for agents (metrics probes, action library)."""

from __future__ import annotations

import math
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from app.topology import ACTION_RISK_TIERS, SERVICE_TOPOLOGY, mesh_http_service_targets, service_base_url

# Business HTTP probes. Chaos middleware skips /health, so these paths are
# the honest place to observe latency, 5xx, and malformed bodies.
# expected statuses are the healthy responses for each probe.
MESH_TRAFFIC_PROBES: dict[str, dict[str, Any]] = {
    "gateway": {"method": "GET", "path": "/api/mesh", "ok_statuses": {200}, "require_json": True},
    "auth-svc": {
        "method": "POST",
        "path": "/login",
        "json": {"username": "demo", "password": "demo"},
        "ok_statuses": {200},
        "require_json": True,
    },
    "catalog-svc": {
        "method": "GET",
        "path": "/products",
        "ok_statuses": {200},
        "require_json": True,
        "samples": 10,
    },
    "orders-svc": {
        "method": "GET",
        "path": "/ready",
        "ok_statuses": {200},
        "require_json": True,
    },
    "payments-svc": {
        "method": "GET",
        "path": "/ready",
        "ok_statuses": {200},
        "require_json": True,
    },
    "inventory-svc": {"method": "GET", "path": "/stock", "ok_statuses": {200}, "require_json": True},
}

# Back-compat for detect scan: catalog listing is the code-bug path.
MESH_TRAFFIC_PATHS: dict[str, str] = {
    service: str(spec["path"]) for service, spec in MESH_TRAFFIC_PROBES.items()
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


async def fetch_service_health(
    client: httpx.AsyncClient, base: str
) -> tuple[int, bool, dict[str, Any]]:
    """GET /health for one mesh service. Does not consult chaos status."""
    status_code = 0
    ok = False
    body: dict[str, Any] = {}
    try:
        r = await client.get(f"{base.rstrip('/')}/health")
        status_code = r.status_code
        ok = r.status_code == 200
        if r.headers.get("content-type", "").startswith("application/json"):
            try:
                parsed = r.json()
                if isinstance(parsed, dict):
                    body = parsed
            except Exception:  # noqa: BLE001
                ok = False
    except Exception:  # noqa: BLE001
        ok = False
    return status_code, ok, body


async def fetch_service_health_and_chaos(
    client: httpx.AsyncClient, base: str
) -> tuple[int, bool, dict[str, Any], list[dict[str, Any]]]:
    """Operator/system view: health plus chaos status. Agents must not use this."""
    status_code, ok, body = await fetch_service_health(client, base)
    chaos_faults: list[dict[str, Any]] = []
    try:
        c = await client.get(f"{base.rstrip('/')}/__chaos__/status")
        if c.status_code == 200:
            chaos_faults = c.json().get("active_faults") or []
    except Exception:  # noqa: BLE001
        pass
    return status_code, ok, body, chaos_faults


def _json_ok(response: httpx.Response) -> bool:
    try:
        response.json()
        return True
    except Exception:  # noqa: BLE001
        return False


async def probe_redis_signal(detected_at: str) -> dict[str, Any]:
    """PING Redis. A crash shows up here without reading chaos status."""
    from app.events import redis_client

    ok = False
    start = time.perf_counter()
    try:
        client = redis_client()
        try:
            ok = bool(await client.ping())
        finally:
            await client.aclose()
    except Exception:  # noqa: BLE001
        ok = False
    latency_ms = (time.perf_counter() - start) * 1000
    value = 1.0 if ok else 0.0
    baseline, z = update_baseline("redis", "up", value)
    return {
        "service": "redis",
        "metric": "up",
        "value": value,
        "baseline": baseline,
        "z_score": z,
        "ok": ok,
        "status_code": 200 if ok else 0,
        "latency_ms": latency_ms,
        "source": "redis",
        "detected_at": detected_at,
    }


async def probe_mesh_signals() -> list[dict[str, Any]]:
    """Collect health, business HTTP, and Redis signals. Chaos status is not used."""
    targets = mesh_http_service_targets()
    signals: list[dict[str, Any]] = []
    detected_at = datetime.now(timezone.utc).isoformat()
    async with httpx.AsyncClient(timeout=8.0) as client:
        for service, base in targets.items():
            start = time.perf_counter()
            status_code, ok, _body = await fetch_service_health(client, base)
            latency_ms = (time.perf_counter() - start) * 1000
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
                        "latency_ms": latency_ms,
                        "source": "health",
                        "detected_at": detected_at,
                    }
                )
            traffic = await probe_service_traffic(client, service, base, detected_at)
            signals.extend(traffic)
    signals.append(await probe_redis_signal(detected_at))
    return signals


async def probe_service_traffic(
    client: httpx.AsyncClient,
    service: str,
    base: str,
    detected_at: str,
) -> list[dict[str, Any]]:
    """Hit a real business endpoint. Chaos status is not consulted."""
    spec = MESH_TRAFFIC_PROBES.get(service)
    if not spec:
        return []
    path = str(spec["path"])
    method = str(spec.get("method") or "GET").upper()
    ok_statuses = set(spec.get("ok_statuses") or {200})
    require_json = bool(spec.get("require_json"))
    samples = max(1, int(spec.get("samples") or 1))
    payload = spec.get("json")

    worst_ok = True
    worst_status = 0
    worst_excerpt = ""
    malformed = False
    max_latency = 0.0
    for _ in range(samples):
        status_code = 0
        ok = False
        excerpt = ""
        start = time.perf_counter()
        try:
            url = f"{base.rstrip('/')}{path}"
            if method == "POST":
                r = await client.post(url, json=payload or {})
            else:
                r = await client.get(url)
            status_code = r.status_code
            excerpt = (r.text or "")[:400]
            json_ok = _json_ok(r) if require_json else True
            if require_json and status_code < 500 and not json_ok:
                malformed = True
                ok = False
            else:
                ok = status_code in ok_statuses and json_ok
        except Exception as exc:  # noqa: BLE001
            excerpt = str(exc)[:400]
            ok = False
        latency_ms = (time.perf_counter() - start) * 1000
        max_latency = max(max_latency, latency_ms)
        if (not ok) or worst_status == 0:
            worst_ok = ok if worst_status == 0 else (worst_ok and ok)
            worst_status = status_code or worst_status
            worst_excerpt = excerpt or worst_excerpt
        if not ok:
            worst_ok = False
            worst_status = status_code
            worst_excerpt = excerpt

    error_value = 0.0 if worst_ok else 1.0
    err_baseline, err_z = update_baseline(service, "http_traffic_error", error_value)
    lat_baseline, lat_z = update_baseline(service, "http_traffic_duration_ms", max_latency)
    slow = max_latency >= 1000
    traffic_ok = worst_ok and not slow
    return [
        {
            "service": service,
            "metric": "http_traffic_error",
            "value": error_value,
            "baseline": err_baseline,
            "z_score": err_z,
            "ok": worst_ok,
            "status_code": worst_status,
            "path": path,
            "body_excerpt": worst_excerpt,
            "latency_ms": max_latency,
            "malformed": malformed,
            "source": "http",
            "detected_at": detected_at,
        },
        {
            "service": service,
            "metric": "http_traffic_duration_ms",
            "value": max_latency,
            "baseline": lat_baseline,
            "z_score": lat_z,
            "ok": traffic_ok,
            "status_code": worst_status,
            "path": path,
            "body_excerpt": worst_excerpt,
            "latency_ms": max_latency,
            "malformed": malformed,
            "source": "http",
            "detected_at": detected_at,
        },
    ]


async def probe_http_error_signals() -> list[dict[str, Any]]:
    """Only real business-HTTP failures. Ignores chaos status."""
    detected_at = datetime.now(timezone.utc).isoformat()
    out: list[dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=8.0) as client:
        for service in MESH_TRAFFIC_PROBES:
            base = service_base_url(service)
            if not base:
                continue
            rows = await probe_service_traffic(client, service, base, detected_at)
            out.extend(
                [
                    s
                    for s in rows
                    if s.get("metric") == "http_traffic_error" and s.get("ok") is False
                ]
            )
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
