"""Strategist — remediation plan scored with action_effectiveness."""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, update

from app.agents.helpers import action_library, pick_plan_for_signature, target_service_from_signature
from app.code_patch import diff_from_replacements, evaluate_patch
from app.db.models import Action, ActionEffectiveness
from app.db.session import SessionLocal
from app.events import set_incident_status, write_agent_event
from app.llm_client import chat_json_async, strip_llm_meta
from app.plan_validation import normalize_plan_steps
from app.state import ReflexState


async def strategist(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    diagnosis = state.get("diagnosis") or {}
    excluded = list(state.get("excluded_actions") or [])
    signature = diagnosis.get("root_cause_signature") or "unknown"
    diagnosed_service = diagnosis.get("service")
    affected = []
    if incident_id:
        from app.db.models import Incident

        async with SessionLocal() as session:
            inc = await session.get(Incident, UUID(str(incident_id)))
            if inc:
                affected = list(inc.affected_services or [])
    if not affected:
        affected = [
            s.get("service")
            for s in (state.get("correlated_signals") or [])
            if s.get("service")
        ]
        affected = list(dict.fromkeys(affected))
    primary = target_service_from_signature(
        signature, affected, diagnosed_service=diagnosed_service
    )
    # normalize_plan_steps falls back to affected[0]; keep the diagnosed service first.
    affected = [primary] + [s for s in affected if s != primary]

    async with SessionLocal() as session:
        rows = (await session.execute(select(ActionEffectiveness))).scalars().all()
        effectiveness = {
            (r.root_cause_signature, r.action_type): {
                "success_count": r.success_count,
                "failure_count": r.failure_count,
            }
            for r in rows
        }

    candidates, chosen = pick_plan_for_signature(
        signature,
        affected,
        effectiveness,
        excluded,
        diagnosed_service=diagnosed_service,
    )
    llm_raw = await chat_json_async(
        system="Pick an SRE remediation plan. Return JSON candidates + chosen_plan.",
        user=(
            f"diagnosis={diagnosis}\nlibrary={action_library()}\n"
            f"effectiveness={ {f'{k[0]}|{k[1]}': v for k, v in effectiveness.items()} }\n"
            f"excluded={excluded}\nfallback_chosen={chosen}"
        ),
        fallback={"candidates": candidates, "chosen_plan": chosen},
    )
    llm_body, llm_meta = strip_llm_meta(dict(llm_raw))
    candidate_actions = normalize_plan_steps(
        llm_body.get("candidates"),
        affected=affected,
        fallback=candidates,
    )
    chosen_plan = normalize_plan_steps(
        llm_body.get("chosen_plan"),
        affected=affected,
        fallback=chosen,
    )
    if not chosen_plan and candidate_actions:
        chosen_plan = candidate_actions[:1]
    if "http_error" in (signature or "") or "code_bug" in (signature or ""):
        if not any(step.get("action_type") == "apply_code_patch" for step in chosen_plan):
            chosen_plan = chosen

    patch_eval: dict[str, Any] | None = None
    if any(step.get("action_type") == "apply_code_patch" for step in chosen_plan):
        ctx = state.get("code_context") or {}
        files = ctx.get("files") or []
        allowed = [f.get("path") for f in files if f.get("path")]
        patch_system = (
            "You write a unified git diff that makes the given service tests pass "
            "and stops HTTP 5xx on the failing path. Return JSON with keys "
            "summary, diff_lines (an array of diff lines), and replacements "
            "(array of {path, old, new} exact source edits). "
            "Diff must be applyable with `git apply -p1`. "
            "Paths must start with target-system/. Only touch the files provided. "
            "Use the logs and failing tests to choose the edit. "
            "Do not claim tests passed."
        )
        patch_user = (
            f"service={primary}\n"
            f"allowed_paths={allowed}\n"
            f"diagnosis={diagnosis.get('summary')}\n"
            f"logs={str(ctx.get('logs') or '')[:4000]}\n"
            f"commits={ctx.get('commits')}\n"
            f"recent_patch={str(ctx.get('recent_patch') or '')[:8000]}\n"
            f"files={[{'path': f.get('path'), 'content': f.get('content')} for f in files]}\n"
        )
        llm_patch: dict[str, Any] = {}
        patch_meta: dict[str, Any] = {}
        diff = ""
        for _attempt in range(4):
            llm_patch_raw = await chat_json_async(
                system=patch_system,
                user=patch_user,
                fallback={"diff": "", "summary": "No patch generated (model unavailable)."},
            )
            llm_patch, patch_meta = strip_llm_meta(dict(llm_patch_raw))
            raw_diff = (
                llm_patch.get("diff")
                or llm_patch.get("patch")
                or llm_patch.get("unified_diff")
                or ""
            )
            lines = llm_patch.get("diff_lines")
            if isinstance(lines, list) and lines:
                diff = "\n".join(str(part).rstrip("\n") for part in lines)
            elif isinstance(raw_diff, list):
                diff = "\n".join(str(part) for part in raw_diff)
            else:
                diff = str(raw_diff)
            replacements = llm_patch.get("replacements") or llm_patch.get("edits") or []
            if (not str(diff).strip()) and isinstance(replacements, list) and replacements:
                try:
                    diff = await asyncio.to_thread(diff_from_replacements, replacements)
                except Exception as exc:  # noqa: BLE001
                    diff = ""
                    llm_patch["replacement_error"] = str(exc)
            patch_eval = await asyncio.to_thread(evaluate_patch, primary, diff)
            if (not patch_eval.get("ok")) and isinstance(replacements, list) and replacements:
                try:
                    alt = await asyncio.to_thread(diff_from_replacements, replacements)
                    alt_eval = await asyncio.to_thread(evaluate_patch, primary, alt)
                    if alt_eval.get("ok") or not str(diff).strip():
                        diff = alt
                        patch_eval = alt_eval
                except Exception:  # noqa: BLE001
                    pass
            if patch_eval.get("ok"):
                break
            patch_user += (
                "\nprevious_diff_failed="
                f"{(patch_eval.get('error') or '')[:500]}\n"
                f"pytest_stdout={(patch_eval.get('test') or {}).get('stdout', '')[:1500]}\n"
                f"pytest_stderr={(patch_eval.get('test') or {}).get('stderr', '')[:1500]}\n"
                "Write a different applyable diff for allowed_paths only."
            )
        if patch_eval is None:
            patch_eval = {"ok": False, "error": "patch not evaluated"}
        patch_eval["summary"] = llm_patch.get("summary")
        patch_eval["llm"] = patch_meta
        summary = str(llm_patch.get("summary") or "").strip()
        tests_line = (
            "Tests were run on this patch and passed."
            if patch_eval.get("ok")
            else "Tests were run on this patch and did not pass. Medic will not open a PR until they pass."
        )
        pr_title = f"Fix {primary} HTTP errors"
        pr_body = "\n".join(
            [
                summary or "Proposed by Reflex Strategist. Review the diff before approval.",
                "",
                f"Service: `{primary}`",
                f"Incident: `{incident_id}`",
                tests_line,
                "This pull request is not merged automatically.",
            ]
        )
        for step in chosen_plan:
            if step.get("action_type") != "apply_code_patch":
                continue
            step["params"] = {
                **(step.get("params") or {}),
                "diff": diff,
                "test": patch_eval.get("test") or {},
                "patch_ok": bool(patch_eval.get("ok")),
                "summary": summary,
                "error": patch_eval.get("error"),
                "pr_title": pr_title,
                "pr_body": pr_body,
            }

    chosen_with_ids: list[dict[str, Any]] = []
    if incident_id:
        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, "planning")
            await session.execute(
                update(Action)
                .where(
                    Action.incident_id == UUID(str(incident_id)),
                    Action.is_chosen.is_(True),
                )
                .values(is_chosen=False)
            )
            for c in candidate_actions:
                session.add(
                    Action(
                        incident_id=UUID(str(incident_id)),
                        action_type=c["action_type"],
                        target_service=c["target_service"],
                        params=c.get("params") or {},
                        risk_tier=int(c["risk_tier"]),
                        predicted_effectiveness=float(c.get("predicted_effectiveness") or 0.5),
                        status="proposed",
                        is_chosen=False,
                    )
                )
            for c in chosen_plan:
                action_id = uuid4()
                session.add(
                    Action(
                        id=action_id,
                        incident_id=UUID(str(incident_id)),
                        action_type=c["action_type"],
                        target_service=c["target_service"],
                        params=c.get("params") or {},
                        risk_tier=int(c["risk_tier"]),
                        predicted_effectiveness=float(c.get("predicted_effectiveness") or 0.5),
                        status="proposed",
                        is_chosen=True,
                    )
                )
                chosen_with_ids.append({**c, "action_id": str(action_id)})
            await session.commit()
    else:
        chosen_with_ids = [{**c, "action_id": str(uuid4())} for c in chosen_plan]

    await write_agent_event(
        incident_id=incident_id,
        agent_name="strategist",
        step_type="plan",
        input_summary={"signature": signature, "excluded": excluded},
        output={"candidates": candidate_actions, "chosen_plan": chosen_with_ids},
        reasoning=(
            "Scored remediation candidates using action_effectiveness "
            f"for signature={signature}; chose "
            f"{[c.get('action_type') for c in chosen_with_ids]}."
            + (
                f" Patch tests {'passed' if patch_eval.get('ok') else 'failed'}."
                if patch_eval
                else ""
            )
        ),
        confidence=0.8,
        evidence={
            "effectiveness_keys": [f"{a}|{b}" for a, b in list(effectiveness.keys())[:5]],
            "llm": llm_meta,
            "patch_ok": None if patch_eval is None else bool(patch_eval.get("ok")),
            "test_stdout": ((patch_eval or {}).get("test") or {}).get("stdout"),
            "test_stderr": ((patch_eval or {}).get("test") or {}).get("stderr"),
            "diff": ((chosen_plan[0].get("params") or {}).get("diff") if chosen_plan else None),
        },
    )
    return {
        "candidate_actions": candidate_actions,
        "chosen_plan": chosen_with_ids or chosen_plan,
        "status": "planning",
        "patch_eval": patch_eval,
    }
