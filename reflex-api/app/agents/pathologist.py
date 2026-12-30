"""Pathologist — root-cause diagnosis with cited evidence."""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

from app.code_context import gather_code_context
from app.db.models import Incident
from app.db.session import SessionLocal
from app.events import set_incident_status, write_agent_event
from app.llm_client import chat_json_async, strip_llm_meta
from app.memory import search_similar
from app.state import ReflexState


def _public_signal(signal: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in signal.items() if k != "chaos_faults"}


def _signal_logs(signal: dict[str, Any]) -> str:
    logs = signal.get("logs") or []
    if isinstance(logs, str):
        return logs.lower()
    return " ".join(str(item) for item in logs).lower()


def _looks_malformed(signal: dict[str, Any]) -> bool:
    excerpt = str(signal.get("body_excerpt") or "")
    logs = _signal_logs(signal)
    if signal.get("malformed"):
        return True
    if "malformed" in logs or "not: valid json" in excerpt.lower():
        return True
    if excerpt.startswith("{not:"):
        return True
    return False


def _infer_fault_class(signal: dict[str, Any]) -> str:
    logs = _signal_logs(signal)
    metric = str(signal.get("metric") or "").lower()
    service = str(signal.get("service") or "")
    latency = float(signal.get("latency_ms") or 0)
    value = float(signal.get("value") or 0)
    z = abs(float(signal.get("z_score") or 0))
    if _looks_malformed(signal):
        return "malformed_response"
    if "memory" in logs or "rss" in logs or metric == "process_rss_bytes":
        return "memory_leak"
    if "pool" in logs or "postgres connection" in logs or metric == "db_pool_in_use":
        return "db_pool_exhaustion"
    if service == "redis" or metric == "up" or "redis process exited" in logs:
        return "crash"
    if (
        "latency" in logs
        or latency >= 1000
        or (metric in {"http_server_duration_ms", "http_traffic_duration_ms"} and (value >= 1000 or z >= 2.5))
    ):
        return "latency"
    if int(signal.get("status_code") or 0) >= 500 or (
        signal.get("source") == "http" and signal.get("ok") is False and not _looks_malformed(signal)
    ):
        return "http_error"
    if metric == "http_error_rate" or "error" in logs:
        return "error_rate"
    return "degradation"


def _heuristic_diagnosis(signals: list[dict[str, Any]], similar: list[dict[str, Any]]) -> dict[str, Any]:
    public = [_public_signal(s) for s in signals]
    malformed = [s for s in public if _looks_malformed(s)]
    if malformed:
        top = malformed[0]
        service = top.get("service", "unknown")
        path = top.get("path") or ""
        signature = f"{str(service).replace('-', '_')}_malformed_response"
        evidence = [
            {
                "type": "http_error",
                "service": service,
                "path": path,
                "status_code": top.get("status_code"),
                "body_excerpt": (top.get("body_excerpt") or "")[:300],
            }
        ]
        return {
            "root_cause": f"{service} malformed_response",
            "root_cause_signature": signature,
            "service": service,
            "confidence": 0.8,
            "evidence": evidence,
            "alternatives": [],
            "summary": f"{service} returned a malformed body on {path or 'a business path'}.",
        }

    # Code-bug path: 5xx on a business endpoint. Expected 404 probe misses are not errors.
    http_errors = [
        s
        for s in public
        if s.get("source") == "http" and int(s.get("status_code") or 0) >= 500
    ]
    if http_errors:
        ranked = sorted(http_errors, key=lambda s: int(s.get("status_code") or 0), reverse=True)
        top = ranked[0]
        service = top.get("service", "unknown")
        path = top.get("path") or ""
        signature = f"{service.replace('-', '_')}_http_error"
        evidence = [
            {
                "type": "http_error",
                "service": service,
                "path": path,
                "status_code": top.get("status_code"),
                "body_excerpt": (top.get("body_excerpt") or "")[:300],
            }
        ]
        return {
            "root_cause": f"{service} HTTP errors on {path or 'traffic'}",
            "root_cause_signature": signature,
            "service": service,
            "confidence": 0.8,
            "evidence": evidence,
            "alternatives": [],
            "summary": (
                f"{service} returned HTTP {top.get('status_code')} on {path or 'a business path'}."
            ),
        }

    ranked = sorted(
        public,
        key=lambda s: (
            1 if s.get("ok") is False else 0,
            1 if float(s.get("latency_ms") or 0) >= 1000 else 0,
            abs(float(s.get("z_score") or 0)),
            float(s.get("value") or 0) if str(s.get("metric") or "") != "up" else 0.0,
        ),
        reverse=True,
    )
    top = ranked[0] if ranked else {"service": "unknown", "metric": "unknown"}
    # Redis down is the cascade root even if a dependent has a louder HTTP error.
    redis_down = next((s for s in public if s.get("service") == "redis" and s.get("ok") is False), None)
    if redis_down:
        top = redis_down
    service = top.get("service", "unknown")
    fault_type = _infer_fault_class(top)
    signature = f"{str(service).replace('-', '_')}_{fault_type}"
    evidence = [
        {
            "type": "metric",
            "service": service,
            "metric": top.get("metric"),
            "value": top.get("value"),
            "z_score": top.get("z_score"),
            "latency_ms": top.get("latency_ms"),
        }
    ]
    if similar:
        evidence.append(
            {
                "type": "historical_incident",
                "incident_id": (similar[0].get("payload") or {}).get("incident_id"),
                "score": similar[0].get("score"),
            }
        )
    return {
        "root_cause": f"{service} {fault_type}",
        "root_cause_signature": signature,
        "service": service,
        "confidence": 0.7,
        "evidence": evidence,
        "alternatives": [
            {"root_cause": f"{s.get('service')} secondary symptom", "confidence": 0.3}
            for s in ranked[1:3]
        ],
        "summary": f"Primary fault attributed to {service} ({fault_type}) from observed metrics and HTTP.",
    }


async def pathologist(state: ReflexState) -> dict[str, Any]:
    incident_id = state.get("incident_id")
    signals = [_public_signal(s) for s in (state.get("correlated_signals") or state.get("raw_signals") or [])]
    text = " ".join(f"{s.get('service')} {s.get('metric')} {s.get('value')}" for s in signals[:8])
    similar = await asyncio.to_thread(search_similar, text or "unknown incident", limit=3)
    fallback = _heuristic_diagnosis(signals, similar)
    blamed = fallback.get("service") or "unknown"
    code_context: dict[str, Any] = {}
    http_fail = any(s.get("source") == "http" and s.get("ok") is False for s in signals)
    if http_fail and blamed:
        code_context = await asyncio.to_thread(gather_code_context, blamed)

    llm_raw = await chat_json_async(
        system=(
            "You are an SRE pathologist. Every diagnosis MUST cite evidence. "
            "Return JSON with root_cause, root_cause_signature, service (the blamed topology "
            "node id, e.g. payments-svc), confidence, evidence(list), alternatives(list), summary. "
            "If HTTP 5xx appears on a business path, prefer a code/http_error signature. "
            "If a body is not valid JSON, use a malformed_response signature. "
            "Cite logs, commits, metrics, and source excerpts you were given. "
            "Do not assume a named bug. Do not use chaos injection metadata. "
            "A signal with ok=true is healthy even if you dislike the probe path."
        ),
        user=(
            f"signals={signals[:15]}\nsimilar={similar}\n"
            f"logs={code_context.get('logs', '')[:4000]}\n"
            f"commits={code_context.get('commits', '')}\n"
            f"files={[{'path': f.get('path'), 'content': (f.get('content') or '')[:4000]} for f in code_context.get('files') or []]}\n"
            "Reject ungrounded claims."
        ),
        fallback=fallback,
    )
    llm, llm_meta = strip_llm_meta(dict(llm_raw))
    evidence = llm.get("evidence") or []
    if not evidence:
        llm = fallback
        evidence = fallback["evidence"]

    http_sig = str(fallback.get("root_cause_signature") or "")
    llm_sig = str(llm.get("root_cause_signature") or "")
    if "http_error" in http_sig:
        llm["root_cause_signature"] = http_sig
        llm["service"] = fallback.get("service") or llm.get("service")
        if not any(isinstance(item, dict) and item.get("type") == "http_error" for item in evidence):
            evidence = list(fallback.get("evidence") or []) + list(evidence)
    elif any(token in http_sig for token in ("_latency", "_malformed_response", "_crash", "_memory_leak", "_db_pool_exhaustion", "_error_rate")):
        llm["root_cause_signature"] = http_sig
        llm["service"] = fallback.get("service") or llm.get("service")
        llm["root_cause"] = fallback.get("root_cause") or llm.get("root_cause")
        llm["summary"] = fallback.get("summary") or llm.get("summary")
        evidence = list(fallback.get("evidence") or evidence)
    elif "404" in llm_sig:
        llm = fallback
        evidence = fallback["evidence"]

    diagnosis = {
        "root_cause": llm.get("root_cause"),
        "root_cause_signature": llm.get("root_cause_signature"),
        "service": llm.get("service") or fallback.get("service"),
        "confidence": float(llm.get("confidence") or 0.7),
        "evidence": evidence,
        "alternatives": llm.get("alternatives") or [],
        "summary": llm.get("summary") or fallback["summary"],
        "code_context": {
            "files": [f.get("path") for f in (code_context.get("files") or [])],
            "commit_excerpt": (code_context.get("commits") or "")[:500],
            "log_excerpt": (code_context.get("logs") or "")[:800],
        }
        if code_context
        else {},
    }

    await write_agent_event(
        incident_id=incident_id,
        agent_name="pathologist",
        step_type="diagnosis",
        input_summary={"signal_count": len(signals), "similar_count": len(similar)},
        output=diagnosis,
        reasoning=diagnosis["summary"],
        confidence=diagnosis["confidence"],
        evidence={
            "items": evidence,
            "llm": llm_meta,
            "http_status": next(
                (s.get("status_code") for s in signals if s.get("source") == "http"),
                None,
            ),
            "files": [f.get("path") for f in (code_context.get("files") or [])],
            "log_excerpt": (code_context.get("logs") or "")[:500],
            "commits": (code_context.get("commits") or "")[:500],
        },
    )

    if incident_id:
        async with SessionLocal() as session:
            await set_incident_status(session, incident_id, "planning")
            inc = await session.get(Incident, UUID(str(incident_id)))
            if inc:
                inc.root_cause_signature = diagnosis["root_cause_signature"]
                inc.root_cause_summary = diagnosis["summary"]
                await session.commit()

    return {"diagnosis": diagnosis, "status": "planning", "code_context": code_context}
