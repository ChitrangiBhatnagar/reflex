"""HTTP approval edge cases (Phase 1 stale-state guards)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.auth import AuthContext, ALL_SCOPES
from app.db.models import Action, Incident
from app.routers.approvals import DecideBody, decide


@pytest.mark.asyncio
async def test_decide_409_when_incident_not_awaiting_approval() -> None:
    action_id = uuid4()
    incident_id = uuid4()
    action = MagicMock(spec=Action)
    action.id = action_id
    action.incident_id = incident_id
    action.is_chosen = True
    action.status = "proposed"

    incident = MagicMock(spec=Incident)
    incident.id = incident_id
    incident.status = "failed"

    session = AsyncMock()

    async def _get(model, key):  # type: ignore[no-untyped-def]
        if model is Action and key == action_id:
            return action
        if model is Incident and key == incident_id:
            return incident
        return None

    session.get = _get
    auth = AuthContext(key_id="test", scopes=frozenset(ALL_SCOPES))

    with pytest.raises(HTTPException) as exc:
        await decide(action_id, DecideBody(decision="approved"), session, auth)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_decide_409_when_action_not_chosen() -> None:
    action_id = uuid4()
    incident_id = uuid4()
    action = MagicMock(spec=Action)
    action.id = action_id
    action.incident_id = incident_id
    action.is_chosen = False
    action.status = "proposed"

    incident = MagicMock(spec=Incident)
    incident.id = incident_id
    incident.status = "awaiting_approval"

    session = AsyncMock()

    async def _get(model, key):  # type: ignore[no-untyped-def]
        if model is Action and key == action_id:
            return action
        if model is Incident and key == incident_id:
            return incident
        return None

    session.get = _get
    auth = AuthContext(key_id="test", scopes=frozenset(ALL_SCOPES))

    with pytest.raises(HTTPException) as exc:
        await decide(action_id, DecideBody(decision="approved"), session, auth)
    assert exc.value.status_code == 409
