"""Additional Phase 1 behavioral coverage."""

from __future__ import annotations


import pytest

from app.llm_client import LLM_META_KEY, chat_json, strip_llm_meta
from app.plan_validation import normalize_plan_steps, policy_max_tier


def test_chat_json_offline_records_fallback_meta(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "offline")
    payload = chat_json("sys", "user", fallback={"ok": True})
    body, meta = strip_llm_meta(payload)
    assert body == {"ok": True}
    assert meta.get("source") == "fallback"
    assert LLM_META_KEY not in body


def test_policy_max_tier_ignores_spoofed_plan_risk_tier() -> None:
    plan = [{"action_type": "failover", "target_service": "redis", "risk_tier": 1}]
    assert policy_max_tier(plan) >= 3


def test_normalize_plan_steps_enforces_policy_tier() -> None:
    steps = normalize_plan_steps(
        [{"action_type": "rollback_deploy", "target_service": "catalog-svc", "risk_tier": 1}],
        affected=["catalog-svc"],
        fallback=[],
    )
    assert steps[0]["risk_tier"] == 2


def test_llm_client_logs_and_does_not_raise_on_provider_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr("app.llm_client._openai_json", lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("down")))
    payload = chat_json("s", "u", fallback={"x": 1})
    _body, meta = strip_llm_meta(payload)
    assert meta["source"] == "fallback"
    assert "error" in meta
