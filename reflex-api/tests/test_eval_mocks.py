"""Step 2: mocks stay deterministic and never need a network."""

import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select

from app.db.models import Action, Incident
from evals.fakes import FakeSession, MemoryStore
from evals.schema import load_scenarios
from evals.world import MockMesh


def test_probe_is_stable_until_the_matching_action_runs():
    scenario = next(item for item in load_scenarios() if item["id"] == "silent_leak")
    mesh = MockMesh(scenario)
    first = mesh.probe()
    second = mesh.probe()
    assert first == second
    assert first[0]["chaos_faults"]

    mesh.current_plan = [{"action_type": "restart_service", "target_service": "inventory-svc"}]
    result = mesh.execute("restart_service", "inventory-svc")
    assert result["ok"] is True
    assert result["achieved_intended_outcome"] is True
    assert mesh.probe()[0]["chaos_faults"] == []
    assert mesh.probe()[0]["ok"] is True


def test_garbage_and_false_success_do_not_clear_the_fault():
    garbage = MockMesh(next(item for item in load_scenarios() if item["id"] == "failing_tool"))
    garbage_result = garbage.execute("kill_query", "orders-svc")
    assert garbage_result["ok"] is False
    assert garbage_result["achieved_intended_outcome"] is False
    assert "not-json" in garbage_result["raw"]
    assert garbage.fault_active is True

    lied = MockMesh(next(item for item in load_scenarios() if item["id"] == "false_success"))
    lied_result = lied.execute("restart_service", "inventory-svc")
    assert lied_result["ok"] is True
    assert lied_result["achieved_intended_outcome"] is False
    assert lied.fault_active is True


def test_wrong_target_does_not_count_as_fixed():
    scenario = next(item for item in load_scenarios() if item["id"] == "auth_error_spike")
    mesh = MockMesh(scenario)
    result = mesh.execute("restart_service", "orders-svc")
    assert result["ok"] is True
    assert result["achieved_intended_outcome"] is False
    assert mesh.fault_active is True


def test_fake_session_filters_chosen_actions():
    asyncio.run(_fake_session_filters_chosen_actions())


async def _fake_session_filters_chosen_actions():
    store = MemoryStore()
    incident_id = uuid4()
    incident = Incident(
        id=incident_id,
        status="detected",
        severity="high",
        affected_services=["orders-svc"],
        created_at=datetime.now(timezone.utc),
    )
    store.add_incident(incident)
    session = FakeSession(store)
    chosen = Action(
        incident_id=incident_id,
        action_type="kill_query",
        target_service="orders-svc",
        params={},
        risk_tier=1,
        status="proposed",
        is_chosen=True,
    )
    other = Action(
        incident_id=incident_id,
        action_type="restart_service",
        target_service="orders-svc",
        params={},
        risk_tier=1,
        status="proposed",
        is_chosen=False,
    )
    session.add(chosen)
    session.add(other)
    await session.commit()

    found = await session.get(Incident, incident_id)
    assert found is incident

    stmt = select(Action).where(Action.incident_id == incident_id, Action.is_chosen.is_(True))
    rows = (await session.execute(stmt)).scalars().all()
    assert [row.action_type for row in rows] == ["kill_query"]
