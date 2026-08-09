"""Provider-agnostic LLM wrapper with deterministic JSON fallback."""

from __future__ import annotations

import json
import os
import re
from typing import Any


def llm_provider() -> str:
    return os.getenv("LLM_PROVIDER", "openai").strip().lower()


def chat_json(system: str, user: str, *, fallback: dict[str, Any]) -> dict[str, Any]:
    """Return parsed JSON from the model, or `fallback` when offline/unconfigured."""
    if llm_provider() == "openai" and os.getenv("OPENAI_API_KEY"):
        try:
            return _openai_json(system, user)
        except Exception:  # noqa: BLE001
            return fallback
    return fallback


def _openai_json(system: str, user: str) -> dict[str, Any]:
    from openai import OpenAI

    model = os.getenv("LLM_MODEL", "gpt-4o-mini")
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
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
