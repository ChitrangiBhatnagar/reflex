"""Provider-agnostic LLM wrapper with Nemotron Nano 3 (default) + deterministic fallback."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Any

logger = logging.getLogger(__name__)

LLM_META_KEY = "_llm_meta"


def llm_provider() -> str:
    return os.getenv("LLM_PROVIDER", "nemotron").strip().lower()


def _nvidia_api_key() -> str:
    return (
        os.getenv("NVIDIA_API_KEY")
        or os.getenv("NEMOTRON_API_KEY")
        or os.getenv("OPENAI_API_KEY")  # legacy alias if someone still sets this
        or ""
    ).strip()


def strip_llm_meta(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    meta = dict(payload.pop(LLM_META_KEY, {}) or {})
    return payload, meta


def chat_json(system: str, user: str, *, fallback: dict[str, Any]) -> dict[str, Any]:
    """Return parsed JSON from the model, or `fallback` when offline/unconfigured."""
    provider = llm_provider()
    key = _nvidia_api_key()

    if provider in {"nemotron", "nvidia", "nim"} and key:
        try:
            parsed = _nemotron_json(system, user, api_key=key)
            return {**parsed, LLM_META_KEY: {"source": "model", "provider": provider}}
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM call failed; using fallback: %s", exc, exc_info=True)
            return {
                **fallback,
                LLM_META_KEY: {"source": "fallback", "provider": provider, "error": str(exc)},
            }

    if provider == "openai" and key:
        try:
            parsed = _openai_json(system, user, api_key=key)
            return {**parsed, LLM_META_KEY: {"source": "model", "provider": "openai"}}
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM call failed; using fallback: %s", exc, exc_info=True)
            return {
                **fallback,
                LLM_META_KEY: {"source": "fallback", "provider": "openai", "error": str(exc)},
            }

    if provider not in {"offline", "deterministic", ""} and not key:
        logger.info("LLM offline for provider=%s (no API key); using fallback", provider)

    return {**fallback, LLM_META_KEY: {"source": "fallback", "provider": provider or "offline"}}


async def chat_json_async(system: str, user: str, *, fallback: dict[str, Any]) -> dict[str, Any]:
    return await asyncio.to_thread(chat_json, system, user, fallback=fallback)


def _nemotron_json(system: str, user: str, *, api_key: str) -> dict[str, Any]:
    """Call NVIDIA Nemotron via the OpenAI-compatible NIM endpoint."""
    from openai import OpenAI

    base_url = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1").rstrip("/")
    model = os.getenv("LLM_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")
    client = OpenAI(api_key=api_key, base_url=base_url)

    json_system = (
        f"{system}\n\n"
        "Respond with a single valid JSON object only. "
        "No markdown fences, no commentary outside JSON."
    )
    create_kwargs: dict[str, Any] = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": json_system},
            {"role": "user", "content": user},
        ],
        "extra_body": {"chat_template_kwargs": {"enable_thinking": False}},
    }
    resp = client.chat.completions.create(**create_kwargs)
    content = (resp.choices[0].message.content or "").strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        parsed = extract_json_object(content)
        if parsed:
            return parsed
        diff = extract_unified_diff(content)
        if diff:
            return {"diff": diff, "summary": "extracted from model text"}
        raise


def _openai_json(system: str, user: str, *, api_key: str) -> dict[str, Any]:
    from openai import OpenAI

    model = os.getenv("LLM_MODEL", "gpt-4o-mini")
    base_url = os.getenv("OPENAI_BASE_URL")  # optional custom gateway
    client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)
    resp = client.chat.completions.create(
        model=model,
        temperature=0.1,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    content = resp.choices[0].message.content or "{}"
    return json.loads(content)


def extract_json_object(text: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return {}
    try:
        parsed = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def extract_unified_diff(text: str) -> str:
    fence = re.search(r"```(?:diff|patch)?\s*\n(.*?)```", text, re.DOTALL)
    if fence:
        return fence.group(1).strip()
    for marker in ("diff --git ", "--- a/"):
        idx = text.find(marker)
        if idx >= 0:
            return text[idx:].strip()
    return ""
