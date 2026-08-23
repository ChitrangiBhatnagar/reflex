"""Configuration for reflex-mcp."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    api_url: str
    api_key: str
    mode: str  # sandbox | staging | production
    timeout: float
    tenant_id: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            api_url=os.getenv("REFLEX_API_URL", "http://localhost:8080").rstrip("/"),
            api_key=os.getenv("REFLEX_API_KEY", "").strip(),
            mode=os.getenv("REFLEX_MODE", "sandbox").strip().lower(),
            timeout=float(os.getenv("REFLEX_HTTP_TIMEOUT", "30")),
            tenant_id=os.getenv("REFLEX_TENANT_ID", "default"),
        )


def chaos_allowed(mode: str) -> bool:
    return mode in {"sandbox", "staging"}
