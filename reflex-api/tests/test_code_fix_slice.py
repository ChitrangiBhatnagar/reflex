"""Code-bug → diagnosis → patch tests → PR slice (no canned fix, no fake pass)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.agents.helpers import pick_plan_for_signature
from app.agents.pathologist import _heuristic_diagnosis
from app.code_patch import evaluate_patch, parse_diff_paths
from app.github_pr import _PROTECTED, open_fix_pr
from app.plan_validation import normalize_plan_steps, policy_max_tier
from app.topology import ACTION_RISK_TIERS

GOOD = 'return min(int(product["price_cents"]) for product in products)'
BAD = 'return min(int(product["price"]) for product in products)'


def _repo() -> Path:
    env = Path(os.getenv("REFLEX_REPO_ROOT", "").strip() or ".")
    if (env / "target-system" / "catalog-svc" / "main.py").is_file():
        return env
    candidate = Path(__file__).resolve().parents[2]
    if (candidate / "target-system" / "catalog-svc" / "main.py").is_file():
        return candidate
    return Path("/workspace")


REPO = _repo()
CATALOG = REPO / "target-system" / "catalog-svc" / "main.py"


def test_apply_code_patch_is_tier2() -> None:
    assert ACTION_RISK_TIERS["apply_code_patch"] == 2
    steps = normalize_plan_steps(
        [{"action_type": "apply_code_patch", "target_service": "catalog-svc", "risk_tier": 1}],
        affected=["catalog-svc"],
        fallback=[],
    )
    assert steps[0]["risk_tier"] == 2
    assert policy_max_tier(steps) == 2


def test_http_error_signature_prefers_code_patch_not_restart() -> None:
    _, chosen = pick_plan_for_signature(
        "catalog_svc_http_error",
        ["catalog-svc"],
        {},
        [],
        diagnosed_service="catalog-svc",
    )
    assert chosen[0]["action_type"] == "apply_code_patch"
    assert chosen[0]["target_service"] == "catalog-svc"


def test_chaos_signatures_do_not_switch_to_code_patch() -> None:
    _, chosen = pick_plan_for_signature(
        "payments_svc_latency",
        ["payments-svc"],
        {},
        [],
    )
    assert chosen[0]["action_type"] != "apply_code_patch"


def test_http_error_diagnosis_ignores_chaos_status() -> None:
    diagnosis = _heuristic_diagnosis(
        [
            {
                "service": "catalog-svc",
                "source": "http",
                "ok": False,
                "status_code": 500,
                "path": "/products",
                "body_excerpt": "Internal Server Error",
                "chaos_faults": [{"fault_type": "latency"}],
            }
        ],
        [],
    )
    assert diagnosis["root_cause_signature"] == "catalog_svc_http_error"
    assert diagnosis["evidence"][0]["type"] == "http_error"
    assert "price_cents" not in str(diagnosis).lower()


def test_parse_diff_rejects_escape() -> None:
    with pytest.raises(ValueError):
        parse_diff_paths("+++ b/../.env\n")


def test_empty_diff_fails_tests_honestly() -> None:
    result = evaluate_patch("catalog-svc", "")
    assert result["ok"] is False


def test_evaluate_patch_uses_real_pytest() -> None:
    original = CATALOG.read_text(encoding="utf-8")
    if GOOD not in original:
        pytest.skip("catalog helper missing")
    broken = original.replace(GOOD, BAD, 1)
    rel = "target-system/catalog-svc/main.py"
    diff = (
        f"--- a/{rel}\n"
        f"+++ b/{rel}\n"
        "@@ -1,1 +1,1 @@\n"
    )
    # Build a real reverse diff via git in evaluate_patch's copy: seed copy is GOOD
    # from the workspace. A patch that introduces BAD should fail tests.
    bad_diff = subprocess_diff(original, broken, rel)
    failed = evaluate_patch("catalog-svc", bad_diff)
    assert failed["ok"] is False
    assert failed.get("test", {}).get("ok") is False

    original = CATALOG.read_text(encoding="utf-8")
    try:
        CATALOG.write_text(original.replace(GOOD, BAD, 1), encoding="utf-8")
        fix_diff = subprocess_diff(CATALOG.read_text(encoding="utf-8"), original, rel)
        passed = evaluate_patch("catalog-svc", fix_diff)
        assert passed["ok"] is True
        assert passed.get("test", {}).get("ok") is True
    finally:
        CATALOG.write_text(original, encoding="utf-8")


def subprocess_diff(old: str, new: str, rel: str) -> str:
    import subprocess
    import tempfile

    tmp = Path(tempfile.mkdtemp())
    (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
    (tmp / rel).write_text(old, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp, check=True, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "s"],
        cwd=tmp,
        check=True,
        capture_output=True,
    )
    (tmp / rel).write_text(new, encoding="utf-8")
    proc = subprocess.run(
        ["git", "diff", "--", rel],
        cwd=tmp,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def test_open_fix_pr_refuses_failed_tests() -> None:
    result = open_fix_pr(
        incident_id="abc",
        service="catalog-svc",
        diff="--- a/target-system/catalog-svc/main.py\n+++ b/target-system/catalog-svc/main.py\n",
        test={"ok": False, "stdout": "failed"},
        branch="reflex/fix-abc",
    )
    assert result["ok"] is False
    assert "tests" in result["error"]


def test_protected_branch_names() -> None:
    assert "main" in _PROTECTED
    assert "master" in _PROTECTED
