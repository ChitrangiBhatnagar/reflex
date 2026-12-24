"""Short-lived HMAC tokens for WebSocket /ws/events (no API key in the browser)."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import time
from typing import Any

AUDIENCE = "ws_events"
DEFAULT_TTL_SECONDS = 120


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def ws_token_secret() -> bytes:
    explicit = os.getenv("REFLEX_WS_TOKEN_SECRET", "").strip()
    if explicit:
        return explicit.encode("utf-8")
    from app.auth import _parse_key_registry

    registry = _parse_key_registry()
    if registry:
        first_secret = next(iter(registry.keys()))
        return hashlib.sha256(first_secret.encode("utf-8")).digest()
    return hashlib.sha256(b"reflex-ws-dev-only").digest()


def mint_ws_token(ttl_seconds: int | None = None) -> str:
    ttl = max(30, int(ttl_seconds or DEFAULT_TTL_SECONDS))
    payload: dict[str, Any] = {
        "aud": AUDIENCE,
        "exp": int(time.time()) + ttl,
    }
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    sig = hmac.new(ws_token_secret(), body, hashlib.sha256).digest()
    return f"{_b64url_encode(body)}.{_b64url_encode(sig)}"


def verify_ws_token(token: str | None) -> bool:
    if not token or "." not in token:
        return False
    body_b64, sig_b64 = token.split(".", 1)
    try:
        body = _b64url_decode(body_b64)
        sig = _b64url_decode(sig_b64)
    except (ValueError, binascii.Error):
        return False
    expected = hmac.new(ws_token_secret(), body, hashlib.sha256).digest()
    if not hmac.compare_digest(sig, expected):
        return False
    try:
        payload = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError:
        return False
    if payload.get("aud") != AUDIENCE:
        return False
    exp = payload.get("exp")
    if not isinstance(exp, int):
        return False
    return exp >= int(time.time())
