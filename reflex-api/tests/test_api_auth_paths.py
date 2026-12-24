"""Auth and key HTTP paths for the Reflex API."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def api_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("REFLEX_AUTH_DISABLED", "false")
    monkeypatch.setenv(
        "REFLEX_API_KEYS",
        "console:test-secret:read,approve,chaos,write,admin",
    )
    monkeypatch.setenv("SEED_ON_STARTUP", "false")
    monkeypatch.setattr("app.main.init_db", AsyncMock())
    monkeypatch.setattr("app.main.ensure_incident_memory_collection", lambda: None)
    monkeypatch.setattr("app.main.get_graph", AsyncMock())
    monkeypatch.setattr("app.main.close_graph_resources", AsyncMock())
    monkeypatch.setattr("app.grace.recover_awaiting_approval_timeouts", AsyncMock())

    from app.main import app

    with TestClient(app) as client:
        yield client


def test_health_is_public(api_client: TestClient) -> None:
    response = api_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_incidents_requires_api_key(api_client: TestClient) -> None:
    response = api_client.get("/api/incidents")
    assert response.status_code == 401


def test_incidents_rejects_invalid_api_key(api_client: TestClient) -> None:
    response = api_client.get("/api/incidents", headers={"X-Reflex-Api-Key": "wrong"})
    assert response.status_code == 403


def test_run_incident_requires_write_scope(api_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REFLEX_API_KEYS", "reader:read-secret:read")
    response = api_client.post(
        "/api/incidents/run",
        headers={"X-Reflex-Api-Key": "read-secret"},
        json={"scenario_id": "connection_pool_exhaustion"},
    )
    assert response.status_code == 403


def test_decide_requires_approve_scope(api_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REFLEX_API_KEYS", "reader:read-secret:read")
    response = api_client.post(
        "/api/approvals/00000000-0000-0000-0000-000000000001/decide",
        headers={"X-Reflex-Api-Key": "read-secret"},
        json={"decision": "approved"},
    )
    assert response.status_code == 403


def test_reachability_requires_api_key(api_client: TestClient) -> None:
    response = api_client.get("/reachability")
    assert response.status_code == 401
