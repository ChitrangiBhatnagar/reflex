"""Minimal async Redis helper."""

from __future__ import annotations

import os
from functools import lru_cache

import redis.asyncio as redis


@lru_cache(maxsize=1)
def redis_url() -> str:
    return os.getenv("REDIS_URL", "redis://redis:6379/0")


def get_redis() -> redis.Redis:
    return redis.from_url(redis_url(), decode_responses=True)
