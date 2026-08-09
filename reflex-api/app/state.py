"""LangGraph state schema for Reflex."""

from __future__ import annotations

from typing import Any, Literal, Optional, TypedDict


class ReflexState(TypedDict, total=False):
    incident_id: str
    raw_signals: list[dict[str, Any]]
    correlated_signals: list[dict[str, Any]]
    service_topology: dict[str, Any]
    diagnosis: Optional[dict[str, Any]]
    candidate_actions: list[dict[str, Any]]
    chosen_plan: list[dict[str, Any]]
    approval_status: Optional[Literal["pending", "approved", "rejected", "auto_approved"]]
    execution_results: list[dict[str, Any]]
    verification_result: Optional[dict[str, Any]]
    retries: int
    max_retries: int
    excluded_actions: list[str]
    scenario_id: Optional[str]
    pending_approval: Optional[dict[str, Any]]
    incident_formed: bool
    status: str
