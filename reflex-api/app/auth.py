"""API key authentication and scoped access for Reflex API."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Callable

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import APIKeyHeader

SCOPE_READ = "read"
SCOPE_APPROVE = "approve"
SCOPE_CHAOS = "chaos"
SCOPE_WRITE = "write"
SCOPE_ADMIN = "admin"

ALL_SCOPES = {SCOPE_READ, SCOPE_APPROVE, SCOPE_CHAOS, SCOPE_WRITE, SCOPE_ADMIN}

# Paths that never require auth (health checks, OpenAPI).
PUBLIC_PATHS = {"/health", "/openapi.json", "/docs", "/redoc"}

_api_key_header = APIKeyHeader(name="X-Reflex-Api-Key", auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    key_id: str
    scopes: frozenset[str]

    def has_scope(self, scope: str) -> bool:
        if SCOPE_ADMIN in self.scopes:
            return True
        return scope in self.scopes


def auth_disabled() -> bool:
    return os.getenv("REFLEX_AUTH_DISABLED", "false").lower() in {"1", "true", "yes"}


def _parse_key_registry() -> dict[str, frozenset[str]]:
    """Parse REFLEX_API_KEYS.

    Format (semicolon-separated entries):
      key_id:secret:read,approve;ops:othersecret:read,approve,chaos

    Legacy: REFLEX_API_KEY + REFLEX_API_KEY_SCOPES for a single dev key.
    """
    registry: dict[str, frozenset[str]] = {}

    raw = os.getenv("REFLEX_API_KEYS", "").strip()
    if raw:
        for entry in raw.split(";"):
            entry = entry.strip()
            if not entry:
                continue
            parts = entry.split(":")
            if len(parts) < 3:
                continue
            key_id, secret, *scope_parts = parts
            scopes_str = scope_parts[0] if scope_parts else "read"
            scopes = frozenset(s.strip() for s in scopes_str.split(",") if s.strip())
            registry[secret] = scopes or frozenset({SCOPE_READ})

    legacy = os.getenv("REFLEX_API_KEY", "").strip()
    if legacy:
        legacy_scopes = os.getenv(
            "REFLEX_API_KEY_SCOPES",
            "read,approve,chaos,write,admin",
        )
        scopes = frozenset(s.strip() for s in legacy_scopes.split(",") if s.strip())
        registry[legacy] = scopes or frozenset({SCOPE_READ})

    return registry


def _extract_bearer_token(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


def resolve_auth(request: Request, api_key: str | None = Security(_api_key_header)) -> AuthContext | None:
    if auth_disabled():
        return AuthContext(key_id="anonymous", scopes=frozenset(ALL_SCOPES))

    if request.url.path in PUBLIC_PATHS:
        return None

    token = api_key or _extract_bearer_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="missing API key (X-Reflex-Api-Key or Bearer)")

    registry = _parse_key_registry()
    if not registry:
        # Auth enabled but no keys configured — fail closed except public paths.
        raise HTTPException(status_code=503, detail="API auth enabled but REFLEX_API_KEYS not configured")

    scopes = registry.get(token)
    if scopes is None:
        raise HTTPException(status_code=403, detail="invalid API key")

    key_id = token[:8] + "…" if len(token) > 8 else token
    return AuthContext(key_id=key_id, scopes=scopes)


def require_scope(*scopes: str) -> Callable:
    needed = frozenset(scopes)

    async def _dep(
        auth: AuthContext | None = Depends(resolve_auth),
    ) -> AuthContext:
        if auth is None:
            return AuthContext(key_id="public", scopes=frozenset({SCOPE_READ}))
        if auth.has_scope(SCOPE_ADMIN):
            return auth
        if not needed.intersection(auth.scopes) and not needed <= auth.scopes:
            # allow if any required scope is present
            if not any(auth.has_scope(s) for s in needed):
                raise HTTPException(
                    status_code=403,
                    detail=f"insufficient scope; need one of: {', '.join(sorted(needed))}",
                )
        return auth

    return _dep
