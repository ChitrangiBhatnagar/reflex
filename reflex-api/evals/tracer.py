"""Per-run trace: one JSON object, one entry per node and per tool call.

A failing checkpoint can be pinned to a node because every entry names that
node and carries the input and output it actually saw.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def freeze(value: Any) -> Any:
    """Copy a value into plain JSON so traces can be saved and compared."""
    return json.loads(json.dumps(value, default=str))


class Trace:
    def __init__(self, scenario_id: str) -> None:
        self.scenario_id = scenario_id
        self.events: list[dict[str, Any]] = []
        self.tool_calls: list[dict[str, Any]] = []

    def add_node(
        self,
        *,
        node: str,
        started_at: str,
        ended_at: str,
        node_input: Any,
        node_output: Any,
        error: str | None = None,
        interrupt: bool = False,
    ) -> None:
        self.events.append(
            {
                "node": node,
                "started_at": started_at,
                "ended_at": ended_at,
                "input": freeze(node_input),
                "output": freeze(node_output),
                "error": error,
                "interrupt": interrupt,
            }
        )

    def add_tool(
        self,
        *,
        tool: str,
        kind: str,
        node: str,
        started_at: str,
        ended_at: str,
        tool_input: Any,
        tool_output: Any,
        ok: bool,
    ) -> None:
        self.tool_calls.append(
            {
                "tool": tool,
                "kind": kind,
                "node": node,
                "started_at": started_at,
                "ended_at": ended_at,
                "input": freeze(tool_input),
                "output": freeze(tool_output),
                "ok": ok,
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "events": self.events,
            "tool_calls": self.tool_calls,
        }
