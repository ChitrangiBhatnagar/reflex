"""Validate and normalize strategist plans (policy tiers, allow-listed actions)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.topology import ACTION_RISK_TIERS, SERVICE_TOPOLOGY

_ALLOWED_SERVICES = frozenset(
    n["id"] for n in SERVICE_TOPOLOGY.get("nodes", []) if n.get("role") in ("edge", "service", "data")
)
_ALLOWED_ACTIONS = frozenset(ACTION_RISK_TIERS.keys())


class PlanStepIn(BaseModel):
    action_type: str
    target_service: str
    params: dict[str, Any] = Field(default_factory=dict)
    predicted_effectiveness: float | None = None
    risk_tier: int | None = None  # ignored after normalization


class PlanStepOut(BaseModel):
    action_type: str
    target_service: str
    params: dict[str, Any]
    risk_tier: int
    predicted_effectiveness: float

    @field_validator("action_type")
    @classmethod
    def known_action(cls, value: str) -> str:
        if value not in _ALLOWED_ACTIONS:
            raise ValueError(f"unknown action_type: {value}")
        return value

    @field_validator("target_service")
    @classmethod
    def known_service(cls, value: str) -> str:
        if value not in _ALLOWED_SERVICES:
            raise ValueError(f"unknown target_service: {value}")
        return value


def _default_target(affected: list[str]) -> str:
    return affected[0] if affected else "gateway"


def normalize_plan_steps(
    raw_steps: list[dict[str, Any]] | None,
    *,
    affected: list[str],
    fallback: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return validated steps with risk_tier from ACTION_RISK_TIERS only."""
    source = raw_steps if raw_steps else fallback
    if not source:
        return []

    normalized: list[dict[str, Any]] = []
    for item in source:
        try:
            parsed = PlanStepIn.model_validate(
                {
                    **item,
                    "target_service": item.get("target_service") or _default_target(affected),
                }
            )
        except Exception:
            continue
        normalized.append(
            PlanStepOut(
                action_type=parsed.action_type,
                target_service=parsed.target_service,
                params=parsed.params,
                risk_tier=int(ACTION_RISK_TIERS[parsed.action_type]),
                predicted_effectiveness=float(parsed.predicted_effectiveness or 0.5),
            ).model_dump()
        )
    if not normalized and fallback:
        return normalize_plan_steps(fallback, affected=affected, fallback=[])
    return normalized


def policy_max_tier(plan: list[dict[str, Any]]) -> int:
    if not plan:
        return 1
    return max(int(ACTION_RISK_TIERS.get(step["action_type"], 3)) for step in plan)
