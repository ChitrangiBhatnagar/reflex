"""Behavioral repros for AUDIT.md known bugs (xfail strict until Phase 1 fixes)."""

from __future__ import annotations

import asyncio
import importlib
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.agents.warden import warden
from app.db.models import Action, Incident
from app.topology import ACTION_RISK_TIERS
from evals.fakes import MemoryStore, session_factory
from evals.harness import run_scenario
from evals.schema import load_scenarios


def _scenario(scenario_id: str) -> dict:
    return next(item for item in load_scenarios() if item["id"] == scenario_id)


def _patch_warden_deps(monkeypatch: pytest.MonkeyPatch, store: MemoryStore) -> None:
    factory = session_factory(store)
    warden_mod = importlib.import_module("app.agents.warden")
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    monkeypatch.setattr("app.events.SessionLocal", factory)
    monkeypatch.setattr(warden_mod, "SessionLocal", factory)

    async def _noop(*_args, **_kwargs) -> None:
        return None

    async def _grace_iso(*_args, **_kwargs) -> str:
        return "2099-01-01T00:00:00+00:00"

    monkeypatch.setattr("app.events.write_agent_event", _noop)
    monkeypatch.setattr("app.events.publish_event", _noop)
    monkeypatch.setattr(warden_mod, "publish_event", _noop)
    monkeypatch.setattr(warden_mod, "set_grace_deadline", _grace_iso)
    monkeypatch.setattr(warden_mod, "get_grace_deadline", _noop)
    monkeypatch.setattr(warden_mod, "schedule_tier2_grace", lambda *_a, **_k: None)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Warden must derive risk_tier from ACTION_RISK_TIERS; failover is Tier 3 and must not auto-approve",
)
@pytest.mark.asyncio
async def test_warden_failover_labeled_tier1_must_not_auto_approve(monkeypatch: pytest.MonkeyPatch) -> None:
    assert ACTION_RISK_TIERS["failover"] >= 3
    store = MemoryStore()
    _patch_warden_deps(monkeypatch, store)

    incident_id = uuid4()
    store.add_incident(
        Incident(
            id=incident_id,
            status="planning",
            severity="high",
            affected_services=["redis"],
            created_at=datetime.now(timezone.utc),
        )
    )
    store.absorb(
        Action(
            id=uuid4(),
            incident_id=incident_id,
            action_type="failover",
            target_service="redis",
            params={},
            risk_tier=1,
            status="proposed",
            is_chosen=True,
        )
    )
    state = {
        "incident_id": str(incident_id),
        "chosen_plan": [
            {
                "action_type": "failover",
                "target_service": "redis",
                "params": {},
                "risk_tier": 1,
            }
        ],
    }
    result = await warden(state)
    assert result.get("approval_status") != "auto_approved"
    assert result.get("status") != "executing"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Tutor must not update action_effectiveness when remediation did not run",
)
def test_rejected_plan_must_not_increment_action_effectiveness(monkeypatch: pytest.MonkeyPatch) -> None:
    scenario = {
        **_scenario("bad_deploy"),
        "effectiveness": [
            {
                "root_cause_signature": "catalog_svc_malformed_response",
                "action_type": "rollback_deploy",
                "success_count": 2,
                "failure_count": 1,
            }
        ],
    }
    run = run_scenario(scenario, monkeypatch, resume_decision="rejected")
    assert run["uncaught"] is None
    assert run["final_state"].get("approval_status") == "rejected"
    store: MemoryStore = run["memory_store"]
    key = ("catalog_svc_malformed_response", "rollback_deploy")
    row = store.effectiveness[key]
    assert row.success_count == 2
    assert row.failure_count == 1, "rejection must not change effectiveness counts"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Tier 2 grace timer must not resume the graph with decision=approved",
)
@pytest.mark.asyncio
async def test_tier2_grace_timer_must_not_call_resume_with_approved(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.grace as grace_mod

    store = MemoryStore()
    factory = session_factory(store)
    incident_id = uuid4()
    store.add_incident(
        Incident(
            id=incident_id,
            status="awaiting_approval",
            severity="high",
            affected_services=["catalog-svc"],
            created_at=datetime.now(timezone.utc),
        )
    )

    monkeypatch.setattr(grace_mod, "SessionLocal", factory)
    resumed: list[tuple[str, str | None]] = []

    async def _fake_resume(iid: str, decision: str, *, via: str | None = None) -> dict:
        resumed.append((decision, via))
        return {"incident_id": iid, "status": "executing"}

    async def _instant_sleep(_seconds: float) -> None:
        return None

    async def _clear_deadline(_incident_id: str) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", _instant_sleep)
    monkeypatch.setattr("app.runner.resume_incident_graph", _fake_resume)
    monkeypatch.setattr(grace_mod, "clear_grace_deadline", _clear_deadline)

    grace_mod.schedule_tier2_grace(str(incident_id), seconds=1)
    task = grace_mod._pending.get(str(incident_id))
    assert task is not None
    await task

    approved = [item for item in resumed if item[0] == "approved"]
    assert not approved, f"grace must not auto-approve; got resume calls: {resumed}"
    grace_mod.cancel_grace(str(incident_id))