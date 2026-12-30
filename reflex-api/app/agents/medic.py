"""Medic — execute approved remediation actions against the sandbox."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select, text

from app.db.models import Action
from app.db.session import SessionLocal, engine
from app.events import redis_client, set_incident_status, write_agent_event
from app.state import ReflexState
from app.github_pr import open_fix_pr
from app.topology import chaos_engine_url


async def _remediate_via_chaos_engine(action_type: str, target: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            f"{chaos_engine_url().rstrip('/')}/remediate",
            json={"action_type": action_type, "target_service": target},
        )
        try:
            body = r.json()
        except Exception:  # noqa: BLE001
            body = {"raw": r.text}
        if r.status_code >= 400:
            return {
                "action": action_type,
                "target": target,
                "ok": False,
                "error": body,
                "mode": "chaos_engine",
            }
        result = body.get("result") or body
        return {
            "action": action_type,
            "target": target,
            "ok": bool(body.get("ok", result.get("ok"))),
            "mode": "chaos_engine",
            **result,
        }


async def _kill_query() -> dict[str, Any]:
    async with engine.begin() as conn:
        result = await conn.execute(
            text(
                """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = current_database()
                  AND pid <> pg_backend_pid()
                  AND state = 'active'
                  AND query ILIKE '%pg_sleep%'
                """
            )
        )
        terminated = result.rowcount or 0
    return {"action": "kill_query", "terminated": terminated, "ok": True}


async def _flush_cache() -> dict[str, Any]:
    r = redis_client()
    try:
        keys = []
        async for key in r.scan_iter("inventory:*"):
            keys.append(key)
        if keys:
            await r.delete(*keys)
        return {"action": "flush_cache", "deleted_keys": len(keys), "ok": True}
    finally:
        await r.aclose()


async def _restart_service(service: str) -> dict[str, Any]:
    return await _remediate_via_chaos_engine("restart_service", service)


async def _rollback_deploy(service: str) -> dict[str, Any]:
    return await _remediate_via_chaos_engine("rollback_deploy", service)


async def _failover(target: str) -> dict[str, Any]:
    return {
        "action": "failover",
        "target": target,
        "ok": True,
        "mode": "simulated",
        "note": "High-risk failover simulated only in sandbox.",
    }


async def _apply_code_patch(
    *,
    incident_id: str | None,
    target: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    test = params.get("test") or {}
    if not params.get("patch_ok") or not test.get("ok"):
        return {
            "action": "apply_code_patch",
            "target": target,
            "ok": False,
            "error": "patch tests did not pass; not opening a PR",
            "test": test,
        }
    branch = f"reflex/fix-{(incident_id or 'incident')[:8]}"
    result = open_fix_pr(
        incident_id=str(incident_id or ""),
        service=target,
        diff=str(params.get("diff") or ""),
        test=test,
        branch=branch,
        title=str(params.get("pr_title") or "") or None,
        body=str(params.get("pr_body") or "") or None,
    )
    return {
        "action": "apply_code_patch",
        "target": target,
        "ok": bool(result.get("ok")),
        "branch": result.get("branch"),
        "pr_url": result.get("pr_url"),
        "base": result.get("base"),
        "error": result.get("error"),
        "test": test,
    }


async def medic(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    if state.get("approval_status") == "rejected":
        await write_agent_event(
            incident_id=incident_id,
            agent_name="medic",
            step_type="action",
            input_summary={},
            output={"skipped": True},
            reasoning="Approval rejected; no actions executed.",
            confidence=1.0,
        )
        return {"execution_results": [{"skipped": True, "reason": "rejected"}], "status": "failed"}

    plan = list(state.get("chosen_plan") or [])
    results: list[dict[str, Any]] = []
    for step in plan:
        action_type = step.get("action_type")
        target = step.get("target_service") or "orders-svc"
        if action_type == "kill_query":
            result = await _kill_query()
        elif action_type == "flush_cache":
            result = await _flush_cache()
        elif action_type == "restart_service":
            result = await _restart_service(target)
        elif action_type == "rollback_deploy":
            result = await _rollback_deploy(target)
        elif action_type == "failover":
            result = await _failover(target)
        elif action_type == "apply_code_patch":
            result = await _apply_code_patch(
                incident_id=str(incident_id) if incident_id else None,
                target=target,
                params=step.get("params") or {},
            )
        else:
            result = {"action": action_type, "ok": False, "error": "unknown action"}
        result["target_service"] = target
        if step.get("action_id"):
            result["action_id"] = step["action_id"]
        results.append(result)

    if incident_id:
        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, "verifying")
            for step, result in zip(plan, results, strict=False):
                action_id = step.get("action_id")
                action: Action | None = None
                if action_id:
                    action = await session.get(Action, UUID(str(action_id)))
                if action is None:
                    rows = (
                        await session.execute(
                            select(Action).where(
                                Action.incident_id == UUID(str(incident_id)),
                                Action.is_chosen.is_(True),
                                Action.action_type == step.get("action_type"),
                                Action.target_service == step.get("target_service"),
                            )
                        )
                    ).scalars().all()
                    action = rows[0] if rows else None
                if not action:
                    continue
                action.status = "succeeded" if result.get("ok") else "failed"
                action.executed_at = datetime.now(timezone.utc)
                action.outcome = "resolved" if result.get("ok") else "no_effect"
            await session.commit()

    await write_agent_event(
        incident_id=incident_id,
        agent_name="medic",
        step_type="action",
        input_summary={"plan": plan},
        output={"execution_results": results},
        reasoning=(
            next(
                (
                    f"Opened PR {r.get('pr_url')} on {r.get('branch')} (base {r.get('base')})."
                    for r in results
                    if r.get("pr_url")
                ),
                f"Executed {len(results)} remediation action(s).",
            )
        ),
        confidence=0.85,
        evidence={
            "results": results,
            "pr_url": next((r.get("pr_url") for r in results if r.get("pr_url")), None),
        },
    )
    return {"execution_results": results, "status": "verifying"}
