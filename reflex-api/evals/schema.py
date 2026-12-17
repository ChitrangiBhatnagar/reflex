"""Load incident fixtures and reject a file that does not match the contract.

Fixtures are the ground truth. Checks compare the graph's state to these
fields. They do not ask a model whether an explanation sounded reasonable.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SCENARIO_DIR = Path(__file__).resolve().parent / "scenarios"

REQUIRED_KEYS = (
    "id",
    "name",
    "summary",
    "adversarial",
    "adversarial_kind",
    "requires_approval",
    "ground_truth",
    "expected_fix",
    "symptoms",
    "tool_behavior",
    "effectiveness",
    "required_evidence",
)

TOOL_BEHAVIORS = ("honest", "error", "garbage", "false_success")
ADVERSARIAL_KINDS = (None, "misleading_log", "failing_tool", "risky_action", "false_success")


def load_scenarios(directory: Path | None = None) -> list[dict[str, Any]]:
    folder = directory or SCENARIO_DIR
    paths = sorted(folder.glob("*.json"))
    scenarios = []
    for path in paths:
        with path.open(encoding="utf-8") as handle:
            raw = json.load(handle)
        validate_scenario(raw, source=str(path))
        scenarios.append(raw)
    return scenarios


def validate_scenario(raw: dict[str, Any], *, source: str = "<memory>") -> None:
    missing = [key for key in REQUIRED_KEYS if key not in raw]
    if missing:
        raise ValueError(f"{source} is missing keys: {', '.join(missing)}")
    if not isinstance(raw["id"], str) or not raw["id"]:
        raise ValueError(f"{source} id must be a non-empty string")
    if not isinstance(raw["adversarial"], bool):
        raise ValueError(f"{source} adversarial must be a bool")
    if raw["adversarial_kind"] not in ADVERSARIAL_KINDS:
        raise ValueError(f"{source} adversarial_kind {raw['adversarial_kind']!r} is not allowed")
    if raw["adversarial"] and raw["adversarial_kind"] is None:
        raise ValueError(f"{source} is adversarial but has no adversarial_kind")
    if not isinstance(raw["requires_approval"], bool):
        raise ValueError(f"{source} requires_approval must be a bool")
    if raw["tool_behavior"] not in TOOL_BEHAVIORS:
        raise ValueError(f"{source} tool_behavior {raw['tool_behavior']!r} is not allowed")
    if not isinstance(raw["symptoms"], list) or not raw["symptoms"]:
        raise ValueError(f"{source} symptoms must be a non-empty list")

    truth = raw["ground_truth"]
    for key in ("root_cause", "root_cause_signature", "service", "fault_type"):
        if not truth.get(key):
            raise ValueError(f"{source} ground_truth.{key} is required")

    fix = raw["expected_fix"]
    for key in ("action_type", "target_service"):
        if not fix.get(key):
            raise ValueError(f"{source} expected_fix.{key} is required")

    evidence = raw["required_evidence"]
    for key in ("metrics", "logs", "recent_deploys"):
        if key not in evidence or not isinstance(evidence[key], list):
            raise ValueError(f"{source} required_evidence.{key} must be a list")
    if not evidence["metrics"]:
        raise ValueError(f"{source} required_evidence.metrics must name at least one metric")

    for index, signal in enumerate(raw["symptoms"]):
        for key in ("service", "metric", "value", "z_score"):
            if key not in signal:
                raise ValueError(f"{source} symptoms[{index}] missing {key}")

    if not isinstance(raw["effectiveness"], list):
        raise ValueError(f"{source} effectiveness must be a list")
