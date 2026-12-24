"""Behavioral tests for Phase 1 safety fixes (formerly strict xfails)."""

from __future__ import annotations

import asyncio
import importlib
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from langgraph.errors import GraphInterrupt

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

    async def _deadline(*_args, **_kwargs) -> str:
        return "2099-01-01T00:00:00+00:00"

    monkeypatch.setattr("app.events.write_agent_event", _noop)
    monkeypatch.setattr("app.events.publish_event", _noop)
    monkeypatch.setattr(warden_mod, "publish_event", _noop)
    monkeypatch.setattr(warden_mod, "set_approval_deadline", _deadline)
    monkeypatch.setattr(warden_mod, "get_approval_deadline", _noop)
    monkeypatch.setattr(warden_mod, "schedule_tier2_approval_timeout", lambda *_a, **_k: None)

    def _interrupt(payload: object) -> object:
        raise GraphInterrupt(payload)

    monkeypatch.setattr(warden_mod, "interrupt", _interrupt)


@pytest.mark.asyncio
async def test_warden_failover_labeled_tier1_requires_interrupt_not_auto_approve(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
            risk_tier=int(ACTION_RISK_TIERS["failover"]),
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
    with pytest.raises(GraphInterrupt):
        await warden(state)


@pytest.mark.asyncio
async def test_warden_non_explicit_approved_decision_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = MemoryStore()
    _patch_warden_deps(monkeypatch, store)
    incident_id = uuid4()
    store.add_incident(
        Incident(
            id=incident_id,
            status="planning",
            severity="high",
            affected_services=["catalog-svc"],
            created_at=datetime.now(timezone.utc),
        )
    )
    plan_step = {
        "action_type": "rollback_deploy",
        "target_service": "catalog-svc",
        "params": {},
        "risk_tier": 2,
    }
    store.absorb(
        Action(
            id=uuid4(),
            incident_id=incident_id,
            action_type="rollback_deploy",
            target_service="catalog-svc",
            params={},
            risk_tier=2,
            status="proposed",
            is_chosen=True,
        )
    )

    warden_mod = importlib.import_module("app.agents.warden")

    def _resume_with_ambiguous(_payload: object) -> dict:
        return {"decision": "pending", "via": "human"}

    monkeypatch.setattr(warden_mod, "interrupt", _resume_with_ambiguous)

    out = await warden(
        {
            "incident_id": str(incident_id),
            "chosen_plan": [plan_step],
        }
    )
    assert out["approval_status"] == "rejected"
    assert out["status"] == "failed"


def test_rejected_plan_does_not_increment_action_effectiveness(monkeypatch: pytest.MonkeyPatch) -> None:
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
    assert row.failure_count == 1


@pytest.mark.asyncio
async def test_tier2_approval_timeout_rejects_instead_of_approving(monkeypatch: pytest.MonkeyPatch) -> None:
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
        return {"incident_id": iid, "status": "failed"}

    async def _instant_sleep(_seconds: float) -> None:
        return None

    async def _clear_deadline(_incident_id: str) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", _instant_sleep)
    monkeypatch.setattr("app.runner.resume_incident_graph", _fake_resume)
    monkeypatch.setattr(grace_mod, "clear_approval_deadline", _clear_deadline)

    grace_mod.schedule_tier2_approval_timeout(str(incident_id), seconds=1)
    task = grace_mod._pending.get(str(incident_id))
    assert task is not None
    await task

    assert resumed == [("rejected", "approval_timeout")]
    grace_mod.cancel_approval_timeout(str(incident_id))
