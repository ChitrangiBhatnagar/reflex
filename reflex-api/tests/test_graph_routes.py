"""Unit tests for LangGraph conditional routing (no I/O)."""

from app.graph import _route_after_auditor, _route_after_correlator, _route_after_warden
from app.state import ReflexState


def test_correlator_routes_to_pathologist_when_incident_formed():
    state: ReflexState = {"incident_formed": True}
    assert _route_after_correlator(state) == "pathologist"


def test_correlator_routes_to_archivist_when_no_incident():
    state: ReflexState = {"incident_formed": False}
    assert _route_after_correlator(state) == "archivist"


def test_warden_routes_to_archivist_on_reject():
    state: ReflexState = {"approval_status": "rejected"}
    assert _route_after_warden(state) == "archivist"


def test_warden_routes_to_medic_when_not_rejected():
    for status in ("approved", "auto_approved", None):
        state: ReflexState = {"approval_status": status}  # type: ignore[typeddict-item]
        assert _route_after_warden(state) == "medic"


def test_auditor_retries_while_budget_remains():
    state: ReflexState = {
        "verification_result": {"resolved": False},
        "retries": 0,
        "max_retries": 2,
        "status": "planning",
    }
    assert _route_after_auditor(state) == "strategist"


def test_auditor_escalates_when_retries_exhausted():
    state: ReflexState = {
        "verification_result": {"resolved": False},
        "retries": 2,
        "max_retries": 2,
        "status": "planning",
    }
    assert _route_after_auditor(state) == "archivist"


def test_auditor_resolves_to_archivist():
    state: ReflexState = {
        "verification_result": {"resolved": True},
        "retries": 0,
        "max_retries": 2,
        "status": "resolved",
    }
    assert _route_after_auditor(state) == "archivist"
