"""Provider-agnostic LLM wrapper with Nemotron Nano 3 (default) + deterministic fallback."""

from __future__ import annotations

import json
import os
import re
from typing import Any


def llm_provider() -> str:
    return os.getenv("LLM_PROVIDER", "nemotron").strip().lower()


def _nvidia_api_key() -> str:
    return (
        os.getenv("NVIDIA_API_KEY")
        or os.getenv("NEMOTRON_API_KEY")
        or os.getenv("OPENAI_API_KEY")  # legacy alias if someone still sets this
        or ""
    ).strip()


def chat_json(system: str, user: str, *, fallback: dict[str, Any]) -> dict[str, Any]:
    """Return parsed JSON from the model, or `fallback` when offline/unconfigured."""
    provider = llm_provider()
    key = _nvidia_api_key()

    if provider in {"nemotron", "nvidia", "nim"} and key:
        try:
            return _nemotron_json(system, user, api_key=key)
        except Exception:  # noqa: BLE001
            return fallback

    if provider == "openai" and key:
        try:
            return _openai_json(system, user, api_key=key)
        except Exception:  # noqa: BLE001
            return fallback

    return fallback


def _nemotron_json(system: str, user: str, *, api_key: str) -> dict[str, Any]:
    """Call NVIDIA Nemotron 3 Nano via the OpenAI-compatible NIM endpoint."""
    from openai import OpenAI

    base_url = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1").rstrip("/")
    model = os.getenv("LLM_MODEL", "nvidia/nemotron-3-nano-30b-a3b")
    client = OpenAI(api_key=api_key, base_url=base_url)

    # Nemotron may not honor response_format=json_object; force JSON in the prompt
    # and parse robustly. Disable "thinking" for lower latency / cleaner JSON.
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
    return json.loads(match.group(0))
