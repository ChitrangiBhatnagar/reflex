"""LangGraph assembly for Reflex agents."""

from __future__ import annotations

import os
from typing import Any, Literal

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.archivist import archivist
from app.agents.auditor import auditor
from app.agents.correlator import correlator
from app.agents.medic import medic
from app.agents.pathologist import pathologist
from app.agents.sentinel import sentinel
from app.agents.strategist import strategist
from app.agents.tutor import tutor
from app.agents.warden import warden
from app.state import ReflexState

_GRAPH = None
_CHECKPOINTER = None


def _route_after_correlator(state: ReflexState) -> Literal["pathologist", "archivist"]:
    if state.get("incident_formed", True):
        return "pathologist"
    return "archivist"


def _route_after_warden(state: ReflexState) -> Literal["medic", "archivist"]:
    if state.get("approval_status") == "rejected":
        return "archivist"
    return "medic"


def _route_after_auditor(state: ReflexState) -> Literal["archivist", "strategist"]:
    verification = state.get("verification_result") or {}
    if verification.get("resolved"):
        return "archivist"
    retries = int(state.get("retries") or 0)
    max_retries = int(state.get("max_retries") or 2)
    if retries < max_retries and state.get("status") == "planning":
        return "strategist"
    return "archivist"


def build_graph(checkpointer: Any | None = None):
    g = StateGraph(ReflexState)
    g.add_node("sentinel", sentinel)
    g.add_node("correlator", correlator)
    g.add_node("pathologist", pathologist)
    g.add_node("strategist", strategist)
    g.add_node("warden", warden)
    g.add_node("medic", medic)
    g.add_node("auditor", auditor)
    g.add_node("archivist", archivist)
    g.add_node("tutor", tutor)

    g.add_edge(START, "sentinel")
    g.add_edge("sentinel", "correlator")
    g.add_conditional_edges("correlator", _route_after_correlator, {
        "pathologist": "pathologist",
        "archivist": "archivist",
    })
    g.add_edge("pathologist", "strategist")
    g.add_edge("strategist", "warden")
    g.add_conditional_edges("warden", _route_after_warden, {
        "medic": "medic",
        "archivist": "archivist",
    })
    g.add_edge("medic", "auditor")
    g.add_conditional_edges("auditor", _route_after_auditor, {
        "strategist": "strategist",
        "archivist": "archivist",
    })
    g.add_edge("archivist", "tutor")
    g.add_edge("tutor", END)

    return g.compile(checkpointer=checkpointer)


def _postgres_checkpointer():
    """Prefer AsyncPostgresSaver; fall back to MemorySaver."""
    try:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
        from psycopg.rows import dict_row
        from psycopg_pool import AsyncConnectionPool
    except Exception:  # noqa: BLE001
        return MemorySaver(), None

    dsn = os.getenv("DATABASE_URL", "postgresql+asyncpg://reflex:reflex@postgres:5432/reflex")
    dsn = dsn.replace("postgresql+asyncpg://", "postgresql://")

    pool = AsyncConnectionPool(
        conninfo=dsn,
        max_size=10,
        open=False,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
    )
    return AsyncPostgresSaver(pool), pool


async def get_graph():
    global _GRAPH, _CHECKPOINTER
    if _GRAPH is not None:
        return _GRAPH

    checkpointer, pool = _postgres_checkpointer()
    if pool is not None:
        await pool.open()
        await checkpointer.setup()
        _CHECKPOINTER = (checkpointer, pool)
    else:
        _CHECKPOINTER = (checkpointer, None)

    _GRAPH = build_graph(checkpointer=checkpointer)
    return _GRAPH


async def close_graph_resources() -> None:
    global _GRAPH, _CHECKPOINTER
    if _CHECKPOINTER and _CHECKPOINTER[1] is not None:
        await _CHECKPOINTER[1].close()
    _GRAPH = None
    _CHECKPOINTER = None
