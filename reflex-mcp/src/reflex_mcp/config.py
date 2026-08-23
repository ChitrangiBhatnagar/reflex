"""Configuration for reflex-mcp."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    api_url: str
    api_key: str
    env: str  # sandbox | staging | production
    timeout: float
    tenant_id: str

    @classmethod
    def from_env(cls) -> "Settings":
        env = (
            os.getenv("REFLEX_ENV")
            or os.getenv("REFLEX_MODE")  # legacy MCP alias
            or "sandbox"
        ).strip().lower()
        return cls(
            api_url=os.getenv("REFLEX_API_URL", "http://localhost:8080").rstrip("/"),
            api_key=os.getenv("REFLEX_API_KEY", "").strip(),
            env=env,
            timeout=float(os.getenv("REFLEX_HTTP_TIMEOUT", "30")),
            tenant_id=os.getenv("REFLEX_TENANT_ID", "default"),
        )


def chaos_allowed(env: str) -> bool:
    return env in {"sandbox", "staging"}
