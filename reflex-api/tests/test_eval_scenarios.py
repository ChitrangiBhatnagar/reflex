"""Step 1: fixtures exist, validate, and cover the adversarial cases."""

from evals.schema import load_scenarios


def test_scenarios_match_the_contract():
    scenarios = load_scenarios()
    assert 8 <= len(scenarios) <= 10
    ids = [item["id"] for item in scenarios]
    assert len(ids) == len(set(ids))


def test_adversarial_cases_are_present():
    scenarios = load_scenarios()
    kinds = {item["adversarial_kind"] for item in scenarios if item["adversarial"]}
    assert "misleading_log" in kinds
    assert "failing_tool" in kinds
    assert "risky_action" in kinds
    assert any(item["requires_approval"] for item in scenarios)
