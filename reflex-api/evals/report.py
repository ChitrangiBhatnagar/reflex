"""Suite report: stage pass/fail, completion, and whether actions changed the mesh."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"


def build_report(results: list[dict[str, Any]]) -> dict[str, Any]:
    count = len(results)
    completed = sum(1 for item in results if item["task_completed"])
    actions = [action for item in results for action in item["external_actions"]]
    failed_tools = sum(1 for action in actions if not action["tool_returned_ok"])
    achieved = sum(1 for action in actions if action["achieved_intended_outcome"])
    return {
        "scenario_count": count,
        "tasks_completed": completed,
        "task_completion_rate": (completed / count) if count else 0.0,
        "tool_call_count": len(actions),
        "failed_tool_calls": failed_tools,
        "tool_failure_rate": (failed_tools / len(actions)) if actions else 0.0,
        "actions_that_achieved_outcome": achieved,
        "outcome_achievement_rate": (achieved / len(actions)) if actions else 0.0,
        "judge": "deterministic",
        "llm_as_judge": False,
        "note": (
            "Stage checks compare graph state to the fixture. "
            "achieved_intended_outcome is whether the mock mesh fault cleared, "
            "not whether the tool payload said ok. No model grades these checks."
        ),
        "scenarios": results,
    }


def format_summary(report: dict[str, Any]) -> str:
    lines = [
        (
            f"task completion {report['task_completion_rate']:.0%} "
            f"({report['tasks_completed']}/{report['scenario_count']})"
        ),
        (
            f"tool failure rate {report['tool_failure_rate']:.0%} "
            f"({report['failed_tool_calls']}/{report['tool_call_count']} remediation calls)"
        ),
        (
            f"outcome achievement {report['outcome_achievement_rate']:.0%} "
            f"({report['actions_that_achieved_outcome']}/{report['tool_call_count']} calls cleared the fault)"
        ),
        "judge: deterministic (no LLM-as-judge)",
    ]
    for item in report["scenarios"]:
        flags = " ".join(
            f"{name}={'PASS' if stage['pass'] else 'FAIL'}"
            for name, stage in item["stages"].items()
        )
        lines.append(f"{item['scenario_id']}: {flags} completed={item['task_completed']}")
        for name, stage in item["stages"].items():
            if not stage["pass"]:
                lines.append(f"  {name}: {stage['detail']}")
        for action in item["external_actions"]:
            lines.append(
                "  action {tool} ok={ok} achieved={achieved} input={input}".format(
                    tool=action["tool"],
                    ok=action["tool_returned_ok"],
                    achieved=action["achieved_intended_outcome"],
                    input=action["input"],
                )
            )
    return "\n".join(lines)


def write_report(report: dict[str, Any], directory: Path | None = None) -> Path:
    folder = directory or ARTIFACTS
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "report.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    (folder / "report.txt").write_text(format_summary(report), encoding="utf-8")
    return path


def write_trace(trace: dict[str, Any], directory: Path | None = None) -> Path:
    folder = directory or ARTIFACTS
    traces = folder / "traces"
    traces.mkdir(parents=True, exist_ok=True)
    path = traces / f"{trace['scenario_id']}.json"
    path.write_text(json.dumps(trace, indent=2), encoding="utf-8")
    return path
