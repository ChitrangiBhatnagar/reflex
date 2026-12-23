"""Step 3: the tracer records nodes and tool calls as JSON."""

from evals.tracer import Trace, freeze


def test_trace_records_a_node_and_a_tool_call():
    trace = Trace("auth_error_spike")
    trace.add_node(
        node="sentinel",
        started_at="2026-10-15T00:00:00+00:00",
        ended_at="2026-10-15T00:00:01+00:00",
        node_input={"incident_id": "abc"},
        node_output={"raw_signals": [{"service": "auth-svc"}]},
    )
    trace.add_tool(
        tool="probe_mesh_signals",
        kind="probe",
        node="sentinel",
        started_at="2026-10-15T00:00:00+00:00",
        ended_at="2026-10-15T00:00:00+00:00",
        tool_input={},
        tool_output={"signal_count": 1},
        ok=True,
    )
    saved = trace.to_dict()
    assert saved["events"][0]["node"] == "sentinel"
    assert saved["events"][0]["error"] is None
    assert saved["tool_calls"][0]["tool"] == "probe_mesh_signals"
    assert saved["tool_calls"][0]["kind"] == "probe"


def test_freeze_turns_non_json_values_into_strings():
    class Marker:
        def __str__(self) -> str:
            return "marker"

    assert freeze({"value": Marker()}) == {"value": "marker"}
