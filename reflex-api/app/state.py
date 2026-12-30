"""LangGraph state schema for Reflex."""

from __future__ import annotations

from typing import Any, Literal, TypedDict


class ReflexState(TypedDict, total=False):
    incident_id: str
    raw_signals: list[dict[str, Any]]
    correlated_signals: list[dict[str, Any]]
    service_topology: dict[str, Any]
    diagnosis: dict[str, Any] | None
    candidate_actions: list[dict[str, Any]]
    chosen_plan: list[dict[str, Any]]
    approval_status: Literal["pending", "approved", "rejected", "auto_approved"] | None
    execution_results: list[dict[str, Any]]
    verification_result: dict[str, Any] | None
    retries: int
    max_retries: int
    excluded_actions: list[str]
    scenario_id: str | None
    pending_approval: dict[str, Any] | None
    incident_formed: bool
    status: str
    code_context: dict[str, Any]
    patch_eval: dict[str, Any]
