"""Static mesh topology used by Correlator / Pathologist / system graph API."""

from __future__ import annotations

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

# Default risk tiers for the action library (Warden is deterministic).
ACTION_RISK_TIERS: dict[str, int] = {
    "kill_query": 1,
    "flush_cache": 1,
    "restart_service": 1,
    "scale_service": 2,
    "rollback_deploy": 2,
    "toggle_feature_flag": 2,
    "failover": 3,
}
