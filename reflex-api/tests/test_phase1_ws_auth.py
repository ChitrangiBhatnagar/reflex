"""WebSocket auth: short-lived tokens, unauthenticated connections refused."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.routers.data import events_ws_token
from app.ws import router as ws_router
from app.ws_auth import mint_ws_token, verify_ws_token


@pytest.fixture()
def ws_app(monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    monkeypatch.setenv("REFLEX_AUTH_DISABLED", "false")
    monkeypatch.setenv("REFLEX_API_KEYS", "tester:secret-key:read,approve")
    monkeypatch.delenv("REFLEX_API_KEY", raising=False)
    mini = FastAPI()
    mini.include_router(ws_router)
    return mini


def test_ws_rejects_connection_without_token(ws_app: FastAPI) -> None:
    client = TestClient(ws_app)
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws/events") as _ws:
            pass
    assert exc.value.code == 4401


def test_ws_accepts_connection_with_valid_token(ws_app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    class _FakePubSub:
        async def subscribe(self, *_args) -> None:
            return None

        async def get_message(self, **_kwargs) -> None:
            return None

        async def unsubscribe(self, *_args) -> None:
            return None

        async def aclose(self) -> None:
            return None

    class _FakeRedis:
        def pubsub(self) -> _FakePubSub:
            return _FakePubSub()

        async def aclose(self) -> None:
            return None

    monkeypatch.setattr("app.ws.redis_client", lambda: _FakeRedis())

    client = TestClient(ws_app)
    token = mint_ws_token(ttl_seconds=120)
    assert verify_ws_token(token)
    with client.websocket_connect(f"/ws/events?token={token}") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello"


@pytest.mark.asyncio
async def test_events_ws_token_mints_verifiable_token() -> None:
    from app.auth import AuthContext, SCOPE_READ

    auth = AuthContext(key_id="console", scopes=frozenset({SCOPE_READ}))
    body = await events_ws_token(auth)
    assert verify_ws_token(body["token"])
