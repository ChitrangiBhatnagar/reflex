"""Run one fixture through the real Reflex graph with mocks underneath.

The nodes, edges, and interrupt are the ones in app.graph and app.agents.
This module only replaces the network, the database, and the model call.
"""

from __future__ import annotations

import asyncio
import contextvars
import importlib
import os
import traceback
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from langgraph.checkpoint.memory import MemorySaver
from langgraph.errors import GraphInterrupt
from langgraph.types import Command

import app.graph as graph_mod
from app.db.models import Incident
from app.topology import SERVICE_TOPOLOGY
from evals.fakes import MemoryStore, session_factory
from evals.tracer import Trace, utc_now
from evals.world import MockMesh

NODE_NAMES = (
    "sentinel",
    "correlator",
    "pathologist",
    "strategist",
    "warden",
    "medic",
    "auditor",
    "archivist",
    "tutor",
)
ORIGINALS = {name: getattr(graph_mod, name) for name in NODE_NAMES}
_CURRENT_NODE: contextvars.ContextVar[str] = contextvars.ContextVar("reflex_eval_node", default="graph")


def run_scenario(
    scenario: dict[str, Any],
    monkeypatch: Any,
    *,
    resume_decision: str | None = None,
    resume_via: str | None = None,
) -> dict[str, Any]:
    """Execute one scenario. Returns the trace, the final state, and interrupt info."""
    return asyncio.run(_run_scenario(scenario, monkeypatch, resume_decision, resume_via))


async def _run_scenario(
    scenario: dict[str, Any],
    monkeypatch: Any,
    resume_decision: str | None = None,
    resume_via: str | None = None,
) -> dict[str, Any]:
    mesh = MockMesh(scenario)
    store = MemoryStore()
    trace = Trace(scenario["id"])
    incident_id = str(uuid4())
    store.add_incident(
        Incident(
            id=incident_id,
            status="detected",
            severity="high",
            affected_services=["unknown"],
            scenario_id=scenario["id"],
            created_at=datetime.now(timezone.utc),
            time_to_detect_ms=0,
        )
    )
    store.seed_effectiveness(scenario.get("effectiveness") or [])
    _silence_external_systems(monkeypatch)
    _install_mocks(monkeypatch, mesh, store, trace)
    _install_node_wrappers(monkeypatch, mesh, trace)

    graph = graph_mod.build_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": incident_id}, "recursion_limit": 25}
    initial = {
        "incident_id": incident_id,
        "raw_signals": [],
        "correlated_signals": [],
        "service_topology": SERVICE_TOPOLOGY,
        "diagnosis": None,
        "candidate_actions": [],
        "chosen_plan": [],
        "approval_status": None,
        "execution_results": [],
        "verification_result": None,
        "retries": 0,
        "max_retries": 2,
        "excluded_actions": [],
        "scenario_id": scenario["id"],
        "pending_approval": None,
        "incident_formed": True,
        "status": "detected",
    }

    uncaught = None
    result: dict[str, Any] = {}
    interrupted_on_first_invoke = False
    try:
        result = await graph.ainvoke(initial, config=config)
    except GraphInterrupt:
        result = {}
        interrupted_on_first_invoke = True
    except Exception as exc:  # noqa: BLE001 — the report has to survive a broken run
        uncaught = "".join(traceback.format_exception(exc))

    if resume_decision is not None:
        payload: dict[str, Any] = {"decision": resume_decision}
        if resume_via:
            payload["via"] = resume_via
        try:
            result = await graph.ainvoke(Command(resume=payload), config=config)
        except GraphInterrupt:
            result = {}
            interrupted_on_first_invoke = True
        except Exception as exc:  # noqa: BLE001
            uncaught = "".join(traceback.format_exception(exc))

    snapshot = await graph.aget_state(config)
    final_state = dict(getattr(snapshot, "values", None) or {})
    if isinstance(result, dict):
        for key, value in result.items():
            if key not in final_state or final_state.get(key) in (None, [], {}):
                final_state[key] = value

    interrupted = (
        interrupted_on_first_invoke
        or _snapshot_interrupted(snapshot)
        or any(event.get("interrupt") for event in trace.events)
    )
    if resume_decision is not None and not _snapshot_interrupted(snapshot):
        interrupted = False
    return {
        "trace": trace.to_dict(),
        "final_state": _plain_state(final_state),
        "interrupted": interrupted,
        "uncaught": uncaught,
        "memory_store": store,
    }


def _silence_external_systems(monkeypatch: Any) -> None:
    # chat_json returns its deterministic fallback unless the provider is a live one.
    monkeypatch.setenv("LLM_PROVIDER", "offline")
    monkeypatch.setenv("NVIDIA_API_KEY", "")
    monkeypatch.setenv("NEMOTRON_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("AUDITOR_WAIT_SECONDS", "0")
    os.environ["LLM_PROVIDER"] = "offline"


def _install_mocks(monkeypatch: Any, mesh: MockMesh, store: MemoryStore, trace: Trace) -> None:
    factory = session_factory(store)
    # app.agents re-exports each node function under the module's name, so a
    # dotted patch of "app.agents.medic.SessionLocal" hits the function. Patch
    # the loaded module object instead.
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    monkeypatch.setattr("app.events.SessionLocal", factory)
    # These modules bind SessionLocal at import time, so patching app.db.session
    # alone leaves them holding the real sessionmaker.
    for module_name in (
        "app.agents.sentinel",
        "app.agents.correlator",
        "app.agents.pathologist",
        "app.agents.auditor",
        "app.agents.strategist",
        "app.agents.warden",
        "app.agents.medic",
        "app.agents.archivist",
        "app.agents.tutor",
    ):
        monkeypatch.setattr(importlib.import_module(module_name), "SessionLocal", factory)

    async def _publish(*_args: Any, **_kwargs: Any) -> None:
        return None

    monkeypatch.setattr("app.events.publish_event", _publish)
    monkeypatch.setattr(importlib.import_module("app.agents.warden"), "publish_event", _publish)

    async def _deadline(*_args: Any, **_kwargs: Any) -> str:
        return "2099-01-01T00:00:00+00:00"

    async def _deadline_get(*_args: Any, **_kwargs: Any) -> None:
        return None

    warden_mod = importlib.import_module("app.agents.warden")
    monkeypatch.setattr(warden_mod, "set_approval_deadline", _deadline)
    monkeypatch.setattr(warden_mod, "get_approval_deadline", _deadline_get)
    monkeypatch.setattr(warden_mod, "schedule_tier2_approval_timeout", lambda *_a, **_k: None)

    async def _probe() -> list[dict[str, Any]]:
        started = utc_now()
        output = mesh.probe()
        trace.add_tool(
            tool="probe_mesh_signals",
            kind="probe",
            node=_CURRENT_NODE.get(),
            started_at=started,
            ended_at=utc_now(),
            tool_input={"scenario_id": mesh.scenario_id},
            tool_output=output,
            ok=True,
        )
        return output

    helpers_mod = importlib.import_module("app.agents.helpers")
    monkeypatch.setattr(helpers_mod, "probe_mesh_signals", _probe)
    for module_name in ("app.agents.sentinel", "app.agents.auditor"):
        monkeypatch.setattr(importlib.import_module(module_name), "probe_mesh_signals", _probe)

    def _similar(*_args: Any, **_kwargs: Any) -> list[dict[str, Any]]:
        trace.add_tool(
            tool="search_similar",
            kind="memory",
            node=_CURRENT_NODE.get(),
            started_at=utc_now(),
            ended_at=utc_now(),
            tool_input={},
            tool_output=[],
            ok=True,
        )
        return []

    def _upsert(**kwargs: Any) -> dict[str, Any]:
        trace.add_tool(
            tool="upsert_incident_memory",
            kind="memory",
            node=_CURRENT_NODE.get(),
            started_at=utc_now(),
            ended_at=utc_now(),
            tool_input={"root_cause_signature": kwargs.get("root_cause_signature")},
            tool_output={"stored": True},
            ok=True,
        )
        return {"stored": True}

    monkeypatch.setattr(importlib.import_module("app.agents.pathologist"), "search_similar", _similar)
    monkeypatch.setattr(importlib.import_module("app.agents.archivist"), "upsert_incident_memory", _upsert)

    def _bind(action_type: str, takes_target: bool):
        async def _run(target: str | None = None) -> dict[str, Any]:
            started = utc_now()
            resolved_target = target if takes_target else mesh.target_for(action_type)
            output = mesh.execute(action_type, resolved_target)
            trace.add_tool(
                tool=action_type,
                kind="remediate",
                node=_CURRENT_NODE.get(),
                started_at=started,
                ended_at=utc_now(),
                tool_input={"action_type": action_type, "target_service": resolved_target},
                tool_output=output,
                ok=bool(output.get("ok")),
            )
            return output

        return _run

    medic_mod = importlib.import_module("app.agents.medic")
    monkeypatch.setattr(medic_mod, "_kill_query", _bind("kill_query", False))
    monkeypatch.setattr(medic_mod, "_flush_cache", _bind("flush_cache", False))
    monkeypatch.setattr(medic_mod, "_restart_service", _bind("restart_service", True))
    monkeypatch.setattr(medic_mod, "_rollback_deploy", _bind("rollback_deploy", True))
    monkeypatch.setattr(medic_mod, "_failover", _bind("failover", True))

    async def _apply_code_patch_mock(
        *,
        incident_id: str | None = None,
        target: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        output = mesh.execute("apply_code_patch", target)
        output["pr_url"] = None
        output["params_present"] = bool(params)
        output["incident_id"] = incident_id
        return output

    monkeypatch.setattr(medic_mod, "_apply_code_patch", _apply_code_patch_mock)


def _install_node_wrappers(monkeypatch: Any, mesh: MockMesh, trace: Trace) -> None:
    for name in NODE_NAMES:
        monkeypatch.setattr(graph_mod, name, _wrap_node(name, ORIGINALS[name], mesh, trace))


def _wrap_node(name: str, function: Any, mesh: MockMesh, trace: Trace):
    async def _wrapped(state: dict[str, Any]) -> dict[str, Any]:
        token = _CURRENT_NODE.set(name)
        started = utc_now()
        if name == "medic":
            mesh.current_plan = list(state.get("chosen_plan") or [])
        try:
            output = await function(state)
        except GraphInterrupt as exc:
            trace.add_node(
                node=name,
                started_at=started,
                ended_at=utc_now(),
                node_input=dict(state),
                node_output={"interrupt": _interrupt_value(exc)},
                interrupt=True,
            )
            raise
        except Exception as exc:  # noqa: BLE001
            trace.add_node(
                node=name,
                started_at=started,
                ended_at=utc_now(),
                node_input=dict(state),
                node_output={},
                error=f"{type(exc).__name__}: {exc}",
            )
            raise
        else:
            trace.add_node(
                node=name,
                started_at=started,
                ended_at=utc_now(),
                node_input=dict(state),
                node_output=output,
            )
            return output
        finally:
            _CURRENT_NODE.reset(token)

    return _wrapped


def _interrupt_value(exc: GraphInterrupt) -> Any:
    values = []
    for arg in exc.args:
        if isinstance(arg, (list, tuple)):
            for item in arg:
                values.append(getattr(item, "value", item))
        else:
            values.append(getattr(arg, "value", arg))
    if len(values) == 1:
        return values[0]
    return values


def _snapshot_interrupted(snapshot: Any) -> bool:
    if snapshot is None:
        return False
    for task in getattr(snapshot, "tasks", None) or []:
        if getattr(task, "interrupts", None):
            return True
    if getattr(snapshot, "interrupts", None):
        return True
    return any("warden" in str(node) for node in (getattr(snapshot, "next", None) or ()))


def _plain_state(state: dict[str, Any]) -> dict[str, Any]:
    kept = {}
    for key in (
        "incident_id",
        "diagnosis",
        "chosen_plan",
        "approval_status",
        "execution_results",
        "verification_result",
        "retries",
        "status",
        "excluded_actions",
        "incident_formed",
    ):
        if key in state:
            kept[key] = state[key]
    return kept
