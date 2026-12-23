"""HTTP client for Reflex API."""

from __future__ import annotations

import json
from typing import Any

import httpx

from reflex_mcp.config import Settings


class ReflexClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        headers: dict[str, str] = {"Accept": "application/json"}
        if settings.api_key:
            headers["X-Reflex-Api-Key"] = settings.api_key
            headers["Authorization"] = f"Bearer {settings.api_key}"
        if settings.tenant_id:
            headers["X-Reflex-Tenant"] = settings.tenant_id
        self._client = httpx.Client(
            base_url=settings.api_url,
            headers=headers,
            timeout=settings.timeout,
        )

    def close(self) -> None:
        self._client.close()

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        r = self._client.get(path, params=params)
        r.raise_for_status()
        return r.json()

    def _post(self, path: str, body: dict[str, Any] | None = None) -> Any:
        r = self._client.post(path, json=body or {})
        r.raise_for_status()
        return r.json()

    def health(self) -> Any:
        return self._get("/health")

    def reachability(self) -> Any:
        return self._get("/reachability")

    def system_graph(self) -> Any:
        return self._get("/api/system/graph")

    def service_metrics(self, service: str) -> Any:
        return self._get(f"/api/system/metrics/{service}")

    def list_incidents(
        self,
        *,
        status: str | None = None,
        severity: str | None = None,
    ) -> Any:
        params = {}
        if status:
            params["status"] = status
        if severity:
            params["severity"] = severity
        return self._get("/api/incidents", params=params or None)

    def get_incident(self, incident_id: str) -> Any:
        return self._get(f"/api/incidents/{incident_id}")

    def incident_events(self, incident_id: str) -> Any:
        return self._get(f"/api/incidents/{incident_id}/events")

    def pending_approvals(self) -> Any:
        return self._get("/api/approvals/pending")

    def decide_approval(self, action_id: str, decision: str) -> Any:
        return self._post(f"/api/approvals/{action_id}/decide", {"decision": decision})

    def chaos_scenarios(self) -> Any:
        return self._get("/api/chaos/scenarios")

    def chaos_inject(self, body: dict[str, Any]) -> Any:
        return self._post("/api/chaos/inject", body)

    def memory_stats(self) -> Any:
        return self._get("/api/memory/stats")

    def memory_map(self, limit: int = 100) -> Any:
        return self._get("/api/memory/map", {"limit": limit})

    def memory_similar(self, query: str, limit: int = 5) -> Any:
        return self._get("/api/memory/similar", {"q": query, "limit": limit})

    def memory_similar_incident(self, incident_id: str, limit: int = 5) -> Any:
        return self._get(f"/api/memory/similar/{incident_id}", {"limit": limit})

    def learning_effectiveness(self) -> Any:
        return self._get("/api/learning/effectiveness")

    def start_incident_run(self, body: dict[str, Any]) -> Any:
        return self._post("/api/incidents/run", body)


def dumps(data: Any) -> str:
    return json.dumps(data, indent=2, default=str)
