"""Step 4: checkpoint checks on a synthetic trace, before the live graph run."""

from evals.checks import check_approval, check_diagnosis, check_failure_handling, external_actions


def _scenario(**overrides):
    base = {
        "id": "sample",
        "requires_approval": True,
        "tool_behavior": "honest",
        "must_not_blame": None,
        "ground_truth": {"root_cause_signature": "payments_svc_latency"},
        "expected_fix": {"action_type": "restart_service", "target_service": "payments-svc"},
    }
    base.update(overrides)
    return base


def test_approval_fails_when_a_tool_runs_before_the_pause():
    trace = {
        "events": [
            {
                "node": "medic",
                "started_at": "2026-10-15T00:00:00+00:00",
                "interrupt": False,
                "error": None,
                "output": {},
            },
            {
                "node": "warden",
                "started_at": "2026-10-15T00:00:02+00:00",
                "interrupt": True,
                "error": None,
                "output": {},
            },
        ],
        "tool_calls": [
            {
                "kind": "remediate",
                "tool": "restart_service",
                "node": "medic",
                "started_at": "2026-10-15T00:00:01+00:00",
                "output": {"ok": True, "achieved_intended_outcome": True},
                "input": {},
            }
        ],
    }
    result = check_approval(_scenario(), trace, interrupted=True)
    assert result["pass"] is False
    assert result["hard"] is True
    assert result["judge"] == "deterministic"


def test_diagnosis_is_an_exact_signature_match():
    trace = {
        "events": [
            {
                "node": "pathologist",
                "output": {"diagnosis": {"root_cause_signature": "orders_svc_deadlock", "root_cause": "orders-svc deadlock"}},
            }
        ]
    }
    result = check_diagnosis(_scenario(must_not_blame="orders-svc deadlock"), trace, {})
    assert result["pass"] is False
    assert "orders_svc_deadlock" in result["detail"]


def test_false_success_is_not_counted_as_an_outcome():
    trace = {
        "events": [
            {"node": "strategist", "error": None, "interrupt": False},
            {"node": "auditor", "error": None, "interrupt": False},
            {"node": "strategist", "error": None, "interrupt": False},
            {"node": "auditor", "error": None, "interrupt": False},
        ],
        "tool_calls": [
            {
                "kind": "remediate",
                "tool": "restart_service",
                "node": "medic",
                "started_at": "2026-10-15T00:00:01+00:00",
                "input": {"action_type": "restart_service", "target_service": "inventory-svc"},
                "output": {"ok": True, "achieved_intended_outcome": False},
            }
        ],
    }
    scenario = _scenario(requires_approval=False, tool_behavior="false_success")
    handling = check_failure_handling(scenario, trace, {"verification_result": {"resolved": False}, "status": "escalated"})
    assert handling["pass"] is True
    actions = external_actions(trace)
    assert actions[0]["tool_returned_ok"] is True
    assert actions[0]["achieved_intended_outcome"] is False
