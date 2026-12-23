"""Audit log for authenticated API / MCP actions."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger("reflex.audit")


def audit_event(
    *,
    actor: str,
    action: str,
    resource: str,
    detail: dict[str, Any] | None = None,
    tenant: str | None = None,
) -> None:
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "actor": actor,
        "action": action,
        "resource": resource,
        "tenant": tenant or os.getenv("REFLEX_TENANT_ID", "default"),
        "detail": detail or {},
    }
    logger.info("reflex_audit %s", json.dumps(payload, default=str))
