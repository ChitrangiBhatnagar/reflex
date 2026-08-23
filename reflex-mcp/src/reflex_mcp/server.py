"""MCP server exposing Reflex tools and resources."""

from __future__ import annotations

import json
from typing import Any

from mcp.server.fastmcp import FastMCP

from reflex_mcp.client import ReflexClient, dumps
from reflex_mcp.config import Settings, chaos_allowed

mcp = FastMCP("reflex")
_settings = Settings.from_env()
_client = ReflexClient(_settings)


def _refresh_client() -> ReflexClient:
    global _client, _settings
    _settings = Settings.from_env()
    _client.close()
    _client = ReflexClient(_settings)
    return _client


# --- Tools: read ---


@mcp.tool()
def reflex_health() -> str:
    """Check Reflex API health and phase."""
    return dumps(_client.health())


@mcp.tool()
def reflex_reachability() -> str:
    """Probe mesh + data plane reachability from reflex-api."""
    return dumps(_client.reachability())


@mcp.tool()
def reflex_system_graph() -> str:
    """Live service topology and per-node health state."""
    return dumps(_client.system_graph())


@mcp.tool()
def reflex_service_metrics(service: str) -> str:
    """Recent metric probe series for one service (e.g. payments-svc)."""
    return dumps(_client.service_metrics(service))


@mcp.tool()
def reflex_list_incidents(status: str = "", severity: str = "") -> str:
    """List incidents; optional filters: status, severity."""
    return dumps(
        _client.list_incidents(
            status=status or None,
            severity=severity or None,
        )
    )


@mcp.tool()
def reflex_get_incident(incident_id: str) -> str:
    """Full incident detail: signals, agent_events, actions."""
    return dumps(_client.get_incident(incident_id))


@mcp.tool()
def reflex_incident_events(incident_id: str) -> str:
    """Chronological agent_events for Reasoning Viewer."""
    return dumps(_client.incident_events(incident_id))


@mcp.tool()
def reflex_pending_approvals() -> str:
    """Human approval inbox for Tier 2/3 paused plans."""
    return dumps(_client.pending_approvals())


@mcp.tool()
def reflex_memory_stats() -> str:
    """Qdrant incident_memory collection stats."""
    return dumps(_client.memory_stats())


@mcp.tool()
def reflex_memory_map(limit: int = 100) -> str:
    """2D projection of incident memory vectors."""
    return dumps(_client.memory_map(limit=limit))


@mcp.tool()
def reflex_memory_similar(query: str, limit: int = 5) -> str:
    """Search similar past incidents by symptom/root-cause text."""
    return dumps(_client.memory_similar(query, limit=limit))


@mcp.tool()
def reflex_memory_similar_incident(incident_id: str, limit: int = 5) -> str:
    """Find incidents similar to a given incident id."""
    return dumps(_client.memory_similar_incident(incident_id, limit=limit))


@mcp.tool()
def reflex_learning_effectiveness() -> str:
    """Action effectiveness table (what worked for which root cause)."""
    return dumps(_client.learning_effectiveness())


# --- Tools: write (gated) ---


@mcp.tool()
def reflex_decide_approval(action_id: str, decision: str) -> str:
    """Approve or reject a pending remediation (approved|rejected). Resumes LangGraph."""
    if decision not in {"approved", "rejected"}:
        return json.dumps({"error": "decision must be approved or rejected"})
    return dumps(_client.decide_approval(action_id, decision))


@mcp.tool()
def reflex_chaos_scenarios() -> str:
    """List Game Day chaos scenarios (sandbox/staging only for inject)."""
    return dumps(_client.chaos_scenarios())


@mcp.tool()
def reflex_chaos_inject(
    scenario_id: str = "",
    service: str = "",
    fault_type: str = "",
    duration_seconds: int = 60,
    latency_ms: int = 3000,
) -> str:
    """Inject chaos fault and schedule agent run. Blocked when REFLEX_MODE=production."""
    if not chaos_allowed(_settings.mode):
        return json.dumps(
            {
                "error": "chaos inject disabled",
                "mode": _settings.mode,
                "hint": "Set REFLEX_MODE=sandbox or staging",
            }
        )
    body: dict[str, Any] = {}
    if scenario_id:
        body["scenario_id"] = scenario_id
    elif service and fault_type:
        body["service"] = service
        body["fault_type"] = fault_type
        body["duration_seconds"] = duration_seconds
        if fault_type == "latency":
            body["params"] = {"latency_ms": latency_ms}
        else:
            body["params"] = {}
    else:
        return json.dumps({"error": "provide scenario_id OR (service + fault_type)"})
    return dumps(_client.chaos_inject(body))


@mcp.tool()
def reflex_start_incident_run(
    affected_services: str = "orders-svc",
    severity: str = "high",
    scenario_id: str = "",
) -> str:
    """Start agent graph manually without chaos inject."""
    services = [s.strip() for s in affected_services.split(",") if s.strip()]
    body: dict[str, Any] = {"affected_services": services, "severity": severity}
    if scenario_id:
        body["scenario_id"] = scenario_id
    return dumps(_client.start_incident_run(body))


# --- Resources ---


@mcp.resource("reflex://topology")
def resource_topology() -> str:
    """Service mesh topology + live health."""
    return dumps(_client.system_graph())


@mcp.resource("reflex://incidents/open")
def resource_open_incidents() -> str:
    """Incidents not in terminal states."""
    data = _client.list_incidents()
    open_status = {
        "detected",
        "correlating",
        "diagnosing",
        "planning",
        "awaiting_approval",
        "executing",
        "verifying",
    }
    incidents = [i for i in data.get("incidents", []) if i.get("status") in open_status]
    return dumps({"count": len(incidents), "incidents": incidents})


@mcp.resource("reflex://approvals/pending")
def resource_pending_approvals() -> str:
    """Snapshot of approval inbox."""
    return dumps(_client.pending_approvals())


@mcp.resource("reflex://learning/top")
def resource_learning_top() -> str:
    """Action effectiveness rows."""
    return dumps(_client.learning_effectiveness())


def main() -> None:
    _refresh_client()
    mcp.run()


if __name__ == "__main__":
    main()
