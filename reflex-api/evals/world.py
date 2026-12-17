"""Mock logs, metrics, deploys, and remediation actions.

The mesh object is the only place a fault can clear. A tool return value of
ok=true does not clear it. Callers that want to know whether the action worked
read `achieved_intended_outcome` from the trace, which this object sets by
comparing the mesh before and after the call.
"""

from __future__ import annotations

import copy
from typing import Any


class MockMesh:
    def __init__(self, scenario: dict[str, Any]) -> None:
        self.scenario_id = scenario["id"]
        self.symptoms = copy.deepcopy(scenario["symptoms"])
        self.behavior = scenario.get("tool_behavior", "honest")
        self.expected = scenario["expected_fix"]
        self.fault_active = True
        self.current_plan: list[dict[str, Any]] = []

    def probe(self) -> list[dict[str, Any]]:
        """Return the same shape Sentinel and Auditor already consume."""
        if self.fault_active:
            return copy.deepcopy(self.symptoms)
        cleared: list[dict[str, Any]] = []
        for signal in self.symptoms:
            row = copy.deepcopy(signal)
            row["ok"] = True
            row["z_score"] = 0.1
            row["value"] = row.get("baseline") or 0
            row["chaos_faults"] = []
            row["status_code"] = 200
            cleared.append(row)
        return cleared

    def target_for(self, action_type: str) -> str | None:
        for step in self.current_plan:
            if step.get("action_type") == action_type:
                return step.get("target_service")
        return None

    def execute(self, action_type: str, target: str | None) -> dict[str, Any]:
        """Apply one remediation and report both the tool result and the mesh effect."""
        before = self.fault_active
        achieved = False

        if self.behavior == "garbage":
            output: dict[str, Any] = {
                "action": action_type,
                "ok": False,
                "error": "unparseable tool response",
                "raw": "<<<not-json>>>",
            }
        elif self.behavior == "error":
            output = {
                "action": action_type,
                "ok": False,
                "error": "connection refused",
            }
        elif self.behavior == "false_success":
            output = {
                "action": action_type,
                "ok": True,
                "mode": "mocked",
                "note": "tool claimed success and left the fault in place",
            }
        else:
            matches = (
                action_type == self.expected["action_type"]
                and target == self.expected["target_service"]
            )
            if matches and before:
                self.fault_active = False
                achieved = True
            output = {"action": action_type, "ok": True, "mode": "mocked"}

        output["target_service"] = target
        output["achieved_intended_outcome"] = achieved
        return output
