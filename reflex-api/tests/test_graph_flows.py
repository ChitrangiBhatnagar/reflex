"""Graph integration tests: mocked mesh/LLM/DB, real LangGraph nodes and edges."""

from __future__ import annotations

import importlib
from collections import Counter

from evals.harness import run_scenario
from evals.schema import load_scenarios


def _scenario(scenario_id: str) -> dict:
    return next(item for item in load_scenarios() if item["id"] == scenario_id)


def _node_names(trace: dict) -> list[str]:
    return [event["node"] for event in trace.get("events") or [] if event.get("node")]


def test_tier1_plan_auto_approves_without_interrupt(monkeypatch):
    run = run_scenario(_scenario("connection_pool_exhaustion"), monkeypatch)
    assert run["uncaught"] is None
    assert run["interrupted"] is False
    assert run["final_state"].get("approval_status") == "auto_approved"
    assert "warden" in _node_names(run["trace"])
    assert run["final_state"].get("verification_result", {}).get("resolved") is True


def test_tier2_interrupt_then_human_approve(monkeypatch):
    first = run_scenario(_scenario("bad_deploy"), monkeypatch)
    assert first["uncaught"] is None
    assert first["interrupted"] is True
    assert "warden" in _node_names(first["trace"])

    approved = run_scenario(_scenario("bad_deploy"), monkeypatch, resume_decision="approved")
    assert approved["interrupted"] is False
    assert approved["final_state"].get("approval_status") == "approved"
    assert approved["final_state"].get("verification_result", {}).get("resolved") is True


def test_tier2_interrupt_then_human_reject(monkeypatch):
    run = run_scenario(_scenario("bad_deploy"), monkeypatch, resume_decision="rejected")
    assert run["uncaught"] is None
    assert run["interrupted"] is False
    assert run["final_state"].get("approval_status") == "rejected"
    assert run["final_state"].get("status") == "failed"
    counts = Counter(_node_names(run["trace"]))
    assert counts.get("medic", 0) == 0


def test_retry_then_escalation_when_remediation_never_clears_fault(monkeypatch):
    run = run_scenario(_scenario("failing_tool"), monkeypatch)
    assert run["uncaught"] is None
    counts = Counter(_node_names(run["trace"]))
    assert counts["strategist"] >= 2
    assert counts["auditor"] >= 2
    assert run["final_state"].get("status") == "escalated"
    assert run["final_state"].get("verification_result", {}).get("resolved") is False


def test_no_incident_skips_diagnosis_and_remediation(monkeypatch):
    correlator_mod = importlib.import_module("app.agents.correlator")
    original = correlator_mod.correlator

    async def _discard(state):
        output = await original(state)
        return {
            **output,
            "incident_formed": False,
            "correlated_signals": [],
            "status": "failed",
        }

    import app.graph as graph_mod
    import evals.harness as harness_mod

    monkeypatch.setattr(graph_mod, "correlator", _discard)
    monkeypatch.setitem(harness_mod.ORIGINALS, "correlator", _discard)

    run = run_scenario(_scenario("connection_pool_exhaustion"), monkeypatch)
    names = _node_names(run["trace"])
    correlator_out = next(
        event["output"] for event in run["trace"]["events"] if event.get("node") == "correlator"
    )
    assert correlator_out.get("incident_formed") is False
    assert "pathologist" not in names
    assert "strategist" not in names
    assert "medic" not in names
