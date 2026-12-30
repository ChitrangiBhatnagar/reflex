"""Static mesh topology used by Correlator / Pathologist / system graph API."""

from __future__ import annotations

import os
from typing import Any

SERVICE_TOPOLOGY: dict[str, Any] = {
    "nodes": [
        {"id": "gateway", "role": "edge"},
        {"id": "auth-svc", "role": "service"},
        {"id": "catalog-svc", "role": "service"},
        {"id": "orders-svc", "role": "service"},
        {"id": "payments-svc", "role": "service"},
        {"id": "inventory-svc", "role": "service"},
        {"id": "postgres", "role": "data"},
        {"id": "redis", "role": "data"},
    ],
    "edges": [
        {"from": "gateway", "to": "auth-svc"},
        {"from": "gateway", "to": "catalog-svc"},
        {"from": "gateway", "to": "orders-svc"},
        {"from": "orders-svc", "to": "payments-svc"},
        {"from": "orders-svc", "to": "inventory-svc"},
        {"from": "orders-svc", "to": "auth-svc"},
        {"from": "orders-svc", "to": "catalog-svc"},
        {"from": "auth-svc", "to": "redis"},
        {"from": "inventory-svc", "to": "redis"},
        {"from": "payments-svc", "to": "redis"},
        {"from": "orders-svc", "to": "postgres"},
        {"from": "orders-svc", "to": "redis"},
    ],
}

# Env var + default base URL for each probeable HTTP microservice.
_MESH_HTTP_SERVICES: dict[str, tuple[str, str]] = {
    "gateway": ("GATEWAY_URL", "http://gateway:8000"),
    "auth-svc": ("AUTH_SVC_URL", "http://auth-svc:8001"),
    "catalog-svc": ("CATALOG_SVC_URL", "http://catalog-svc:8002"),
    "orders-svc": ("ORDERS_SVC_URL", "http://orders-svc:8003"),
    "payments-svc": ("PAYMENTS_SVC_URL", "http://payments-svc:8004"),
    "inventory-svc": ("INVENTORY_SVC_URL", "http://inventory-svc:8005"),
}

# Default risk tiers for the action library (Warden is deterministic).
ACTION_RISK_TIERS: dict[str, int] = {
    "kill_query": 1,
    "flush_cache": 1,
    "restart_service": 1,
    "scale_service": 2,
    "rollback_deploy": 2,
    "toggle_feature_flag": 2,
    "apply_code_patch": 2,
    "failover": 3,
}


def mesh_http_service_targets() -> dict[str, str]:
    """Base URLs for mesh microservices (health / chaos probes)."""
    return {
        service_id: os.getenv(env_var, default)
        for service_id, (env_var, default) in _MESH_HTTP_SERVICES.items()
    }


def service_base_url(service_id: str) -> str | None:
    """Configured base URL for a known HTTP service node, or None."""
    entry = _MESH_HTTP_SERVICES.get(service_id)
    if not entry:
        return None
    env_var, default = entry
    return os.getenv(env_var, default)


def chaos_engine_url() -> str:
    return os.getenv("CHAOS_ENGINE_URL", "http://chaos-engine:8100")


def mesh_reachability_targets() -> dict[str, str]:
    """All dependency endpoints used by `/reachability` (services + data plane)."""
    return {
        **mesh_http_service_targets(),
        "chaos-engine": chaos_engine_url(),
        "postgres": os.getenv("POSTGRES_HOST", "postgres:5432"),
        "redis": os.getenv("REDIS_URL", "redis://redis:6379/0"),
        "qdrant": os.getenv("QDRANT_URL", "http://qdrant:6333"),
    }
