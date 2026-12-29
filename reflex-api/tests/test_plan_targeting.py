"""Strategist must bind remediations to the diagnosed service, not blast-radius[0]."""

from app.agents.helpers import pick_plan_for_signature, target_service_from_signature


def test_signature_maps_to_topology_service() -> None:
    assert target_service_from_signature("payments_svc_latency", ["orders-svc", "payments-svc"]) == "payments-svc"
    assert target_service_from_signature("redis_crash", ["auth-svc", "redis"]) == "redis"
    assert target_service_from_signature("orders_svc_db_pool_exhaustion", []) == "orders-svc"
    assert (
        target_service_from_signature(
            "unknown",
            ["orders-svc"],
            diagnosed_service="payments-svc",
        )
        == "payments-svc"
    )


def test_pick_plan_targets_payments_not_alphabetically_first_orders() -> None:
    _, chosen = pick_plan_for_signature(
        "payments_svc_latency",
        ["orders-svc", "payments-svc"],
        {},
        [],
    )
    assert chosen[0]["action_type"] == "restart_service"
    assert chosen[0]["target_service"] == "payments-svc"


def test_pick_plan_targets_redis_not_auth_for_cascade() -> None:
    _, chosen = pick_plan_for_signature(
        "redis_crash",
        ["auth-svc", "inventory-svc", "payments-svc", "redis"],
        {},
        [],
    )
    assert chosen[0]["action_type"] == "flush_cache"
    assert chosen[0]["target_service"] == "redis"
