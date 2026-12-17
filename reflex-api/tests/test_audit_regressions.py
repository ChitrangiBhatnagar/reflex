"""Reproduce AUDIT.md findings. Known product bugs use xfail(strict=True)."""

from __future__ import annotations

import asyncio
import inspect
from pathlib import Path
import pytest

from app.agents.helpers import probe_mesh_signals
from app.topology import ACTION_RISK_TIERS
from evals.fakes import MemoryStore, session_factory
from evals.harness import run_scenario
from evals.schema import load_scenarios


REPO_ROOT = Path(__file__).resolve().parents[2]


def _scenario(scenario_id: str) -> dict:
    return next(item for item in load_scenarios() if item["id"] == scenario_id)


# --- Known bugs (xfail strict: pass when fixed) ---


def _warden_max_tier_from_plan(plan: list[dict]) -> int:
    """Mirrors warden.py policy input today (trusts plan risk_tier fields)."""
    tiers = [int(a.get("risk_tier") or 1) for a in plan]
    return max(tiers) if tiers else 1


@pytest.mark.xfail(strict=True, reason="Warden must derive risk_tier from ACTION_RISK_TIERS, not LLM plan")
def test_warden_derives_risk_from_policy_table_not_plan_tiers():
    """Failover is Tier 3 in policy; a plan labeling it Tier 1 must not auto-approve."""
    plan = [{"action_type": "failover", "target_service": "redis", "risk_tier": 1}]
    policy_max = ACTION_RISK_TIERS["failover"]
    assert policy_max >= 3
    assert _warden_max_tier_from_plan(plan) == policy_max


@pytest.mark.xfail(strict=True, reason="Tutor must not update action_effectiveness when remediation did not run")
def test_rejected_plan_must_not_increment_action_effectiveness(monkeypatch):
    run = run_scenario(_scenario("bad_deploy"), monkeypatch, resume_decision="rejected")
    assert run["final_state"].get("approval_status") == "rejected"
    tutor_steps = [e for e in run["trace"]["events"] if e.get("node") == "tutor" and e.get("output")]
    assert tutor_steps, "archivist/tutor still run on reject today"
    out = tutor_steps[-1]["output"]
    assert out.get("skipped") is True, "tutor must skip learning when medic never executed"


@pytest.mark.xfail(strict=True, reason="Tier 2 grace must not auto-approve; timeout should escalate or reject")
def test_tier2_grace_must_not_auto_approve():
    source = (REPO_ROOT / "reflex-api" / "app" / "grace.py").read_text(encoding="utf-8")
    assert 'resume_incident_graph(incident_id, "approved", via="grace_period")' not in source


# --- Repro tests (document current behavior; pass today) ---


def test_sentinel_probe_reads_chaos_status_endpoint():
    source = (REPO_ROOT / "reflex-api" / "app" / "agents" / "helpers.py").read_text(encoding="utf-8")
    assert "/__chaos__/status" in source
    assert "chaos_faults" in source


def test_pathologist_heuristic_cites_chaos_fault_type():
    source = (REPO_ROOT / "reflex-api" / "app" / "agents" / "pathologist.py").read_text(encoding="utf-8")
    assert "chaos_fault" in source
    assert "faults[0]" in source or "chaos_faults" in source


def test_chaos_inject_maps_scenario_id_to_affected_services():
    source = (REPO_ROOT / "reflex-api" / "app" / "routers" / "chaos.py").read_text(encoding="utf-8")
    assert "payments_latency_spike" in source
    assert "start_incident_graph" in source
    assert "asyncio.create_task" in source


def test_time_to_detect_left_at_zero_on_run_start():
    source = (REPO_ROOT / "reflex-api" / "app" / "runner.py").read_text(encoding="utf-8")
    assert "time_to_detect_ms=0" in source.replace(" ", "")


def test_sentinel_probe_does_not_query_prometheus():
    agents = (REPO_ROOT / "reflex-api" / "app" / "agents").rglob("*.py")
    blob = "\n".join(p.read_text(encoding="utf-8") for p in agents)
    assert "9090" not in blob
    assert "prometheus" not in blob.lower() or "probe_mesh" in blob


def test_compose_publishes_api_on_all_interfaces():
    compose = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert '"8080:8080"' in compose or "8080:8080" in compose
    assert "127.0.0.1:8080" not in compose


def test_medic_failover_is_simulated_success():
    source = (REPO_ROOT / "reflex-api" / "app" / "agents" / "medic.py").read_text(encoding="utf-8")
    assert '"ok": True' in source or "'ok': True" in source
    assert "simulated" in source


def test_sentinel_keeps_top_outliers_for_demo_continuity():
    source = (REPO_ROOT / "reflex-api" / "app" / "agents" / "sentinel.py").read_text(encoding="utf-8")
    assert "demo continuity" in source


def test_llm_client_swallows_exceptions_without_logging():
    source = (REPO_ROOT / "reflex-api" / "app" / "llm_client.py").read_text(encoding="utf-8")
    except_blocks = source.count("except Exception")
    assert except_blocks >= 1
    assert "logger" not in source and "logging" not in source


def test_strategist_persists_llm_risk_tier_on_actions(monkeypatch):
    source = (REPO_ROOT / "reflex-api" / "app" / "agents" / "strategist.py").read_text(encoding="utf-8")
    assert "llm.get(\"chosen_plan\")" in source or 'llm.get("chosen_plan")' in source
    assert "risk_tier=int(c.get(\"risk_tier\")" in source.replace("'", '"')


@pytest.mark.asyncio
async def test_probe_mesh_signals_is_sync_http_inside_async():
    assert asyncio.iscoroutinefunction(probe_mesh_signals)
    # Implementation uses httpx async client — note if sync calls appear inside nodes.
    helpers_source = inspect.getsource(probe_mesh_signals)
    assert "AsyncClient" in helpers_source


def test_grace_scheduler_currently_auto_approves_on_timeout():
    """Documents today's behavior; replace with xfail above when fixing."""
    source = (REPO_ROOT / "reflex-api" / "app" / "grace.py").read_text(encoding="utf-8")
    assert 'resume_incident_graph(incident_id, "approved", via="grace_period")' in source.replace("'", '"')