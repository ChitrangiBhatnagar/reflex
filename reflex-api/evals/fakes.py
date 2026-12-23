"""In-memory stand-in for Postgres rows the agents read and write.

The real nodes call SessionLocal, session.get, and session.execute(select(...)).
This fake understands those calls so the graph can run without a database.
It does not pretend to be a SQL engine beyond the queries the agents issue.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy.sql.dml import Update
from sqlalchemy.sql.elements import BindParameter, False_, True_

from app.db.models import Action, ActionEffectiveness, AgentEvent, Approval, Incident


class MemoryStore:
    def __init__(self) -> None:
        self.incidents: dict[str, Incident] = {}
        self.actions: list[Action] = []
        self.approvals: list[Approval] = []
        self.events: list[AgentEvent] = []
        self.effectiveness: dict[tuple[str, str], ActionEffectiveness] = {}

    def add_incident(self, incident: Incident) -> None:
        self.incidents[str(incident.id)] = incident

    def seed_effectiveness(self, rows: list[dict[str, Any]]) -> None:
        for row in rows:
            obj = ActionEffectiveness(
                root_cause_signature=row["root_cause_signature"],
                action_type=row["action_type"],
                success_count=int(row.get("success_count") or 0),
                failure_count=int(row.get("failure_count") or 0),
                last_updated=datetime.now(timezone.utc),
            )
            key = (obj.root_cause_signature, obj.action_type)
            self.effectiveness[key] = obj

    def absorb(self, obj: Any) -> None:
        if isinstance(obj, Incident):
            self.incidents[str(obj.id)] = obj
        elif isinstance(obj, Action):
            if obj not in self.actions:
                self.actions.append(obj)
        elif isinstance(obj, Approval):
            if obj not in self.approvals:
                self.approvals.append(obj)
        elif isinstance(obj, AgentEvent):
            if obj not in self.events:
                self.events.append(obj)
        elif isinstance(obj, ActionEffectiveness):
            key = (obj.root_cause_signature, obj.action_type)
            self.effectiveness[key] = obj

    def all_of(self, model: type) -> list[Any]:
        if model is Incident:
            return list(self.incidents.values())
        if model is Action:
            return list(self.actions)
        if model is Approval:
            return list(self.approvals)
        if model is AgentEvent:
            return list(self.events)
        if model is ActionEffectiveness:
            return list(self.effectiveness.values())
        return []


def _right_hand_value(expr: Any) -> Any:
    if isinstance(expr, BindParameter):
        return expr.effective_value
    if isinstance(expr, True_):
        return True
    if isinstance(expr, False_):
        return False
    return getattr(expr, "value", expr)


def _matches(row: Any, criterion: Any) -> bool:
    key = criterion.left.key
    expected = _right_hand_value(criterion.right)
    actual = getattr(row, key)
    if hasattr(actual, "hex") or hasattr(expected, "hex"):
        return str(actual) == str(expected)
    return actual == expected


class FakeResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def scalars(self) -> FakeResult:
        return self

    def all(self) -> list[Any]:
        return list(self._rows)


class FakeSession:
    """Async session the agents can `async with` or close by hand."""

    def __init__(self, store: MemoryStore) -> None:
        self.store = store
        self.pending: list[Any] = []

    async def __aenter__(self) -> FakeSession:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        return False

    async def get(self, model: type, key: Any) -> Any:
        if model is Incident:
            return self.store.incidents.get(str(key))
        if model is Action:
            for action in self.store.actions:
                if str(action.id) == str(key):
                    return action
            return None
        if model is ActionEffectiveness:
            signature, action_type = key
            return self.store.effectiveness.get((signature, action_type))
        return None

    def add(self, obj: Any) -> None:
        if isinstance(obj, (Action, Approval, AgentEvent)) and getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if isinstance(obj, AgentEvent) and getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(timezone.utc)
        self.pending.append(obj)

    async def commit(self) -> None:
        for obj in self.pending:
            self.store.absorb(obj)
        self.pending.clear()

    async def refresh(self, obj: Any) -> None:
        if hasattr(obj, "id") and getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(timezone.utc)

    async def close(self) -> None:
        return None

    async def execute(self, statement: Any) -> FakeResult:
        if isinstance(statement, Update):
            model = getattr(statement, "entity", None) or Action
            rows = list(self.store.all_of(model))
            for criterion in getattr(statement, "_where_criteria", ()):
                rows = [row for row in rows if _matches(row, criterion)]
            values: dict[str, Any] = {}
            for key, bind in getattr(statement, "_values", {}).items():
                col_name = key.key if hasattr(key, "key") else str(key)
                val = bind.value if hasattr(bind, "value") else bind
                values[col_name] = val
            for row in rows:
                for name, val in values.items():
                    setattr(row, name, val)
            return FakeResult([])

        model = statement.column_descriptions[0]["entity"]
        rows = self.store.all_of(model)
        for criterion in getattr(statement, "_where_criteria", ()):
            rows = [row for row in rows if _matches(row, criterion)]
        return FakeResult(rows)


def session_factory(store: MemoryStore):
    def _open() -> FakeSession:
        return FakeSession(store)

    return _open
