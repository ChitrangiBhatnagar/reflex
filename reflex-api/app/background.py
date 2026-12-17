"""Track background asyncio tasks so failures are logged."""

from __future__ import annotations

import asyncio
import logging
from typing import Coroutine

logger = logging.getLogger(__name__)
_tasks: set[asyncio.Task[None]] = set()


def spawn_background(coro: Coroutine[None, None, None], *, name: str) -> asyncio.Task[None]:
    task = asyncio.create_task(coro, name=name)
    _tasks.add(task)

    def _done(t: asyncio.Task[None]) -> None:
        _tasks.discard(t)
        if t.cancelled():
            return
        exc = t.exception()
        if exc is not None:
            logger.exception("background task %s failed", name, exc_info=exc)

    task.add_done_callback(_done)
    return task
