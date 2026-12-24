"""WebSocket fan-out of Redis pub/sub events."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.auth import auth_disabled
from app.events import EVENTS_CHANNEL, redis_client
from app.ws_auth import verify_ws_token

router = APIRouter(tags=["ws"])


@router.websocket("/ws/events")
async def ws_events(websocket: WebSocket) -> None:
    if not auth_disabled():
        token = websocket.query_params.get("token")
        if not verify_ws_token(token):
            await websocket.close(code=4401, reason="unauthorized")
            return
    await websocket.accept()
    r = redis_client()
    pubsub = r.pubsub()
    await pubsub.subscribe(EVENTS_CHANNEL)
    try:
        await websocket.send_json({"type": "hello", "payload": {"channel": EVENTS_CHANNEL}})
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message and message.get("type") == "message":
                data = message.get("data")
                if isinstance(data, str):
                    await websocket.send_text(data)
                else:
                    await websocket.send_json(data)
            else:
                # Keepalive ping / allow disconnect detection
                try:
                    await asyncio.wait_for(websocket.receive_text(), timeout=0.01)
                except asyncio.TimeoutError:
                    pass
                except WebSocketDisconnect:
                    break
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(EVENTS_CHANNEL)
        await pubsub.aclose()
        await r.aclose()
