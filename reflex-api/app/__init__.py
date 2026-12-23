"""Reflex API package.

The FastAPI app is exposed lazily so tests can import agent/graph modules without
pulling the full ASGI stack or external services at import time.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import FastAPI as FastAPI  # noqa: F401

__all__ = ["app"]


def __getattr__(name: str):
    if name == "app":
        from app.main import app as fastapi_app

        return fastapi_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
