from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from wows_remote_agent.app import build_app


def test_health_is_public_and_status_is_protected(config_path: Path) -> None:
    app = build_app(config_path)
    with TestClient(app) as client:
        health = client.get("/health")
        unauthorized = client.get("/v1/status")
        authorized = client.get(
            "/v1/status",
            headers={"Authorization": "Bearer test-token-that-is-definitely-longer-than-32-chars"},
        )

    assert health.status_code == 200
    assert unauthorized.status_code == 401
    assert authorized.status_code == 200
    assert authorized.json()["service"] == "wows-remote-agent"


def test_confirmation_gate_over_http(config_path: Path) -> None:
    app = build_app(config_path)
    headers = {"Authorization": "Bearer test-token-that-is-definitely-longer-than-32-chars"}
    with TestClient(app) as client:
        blocked = client.post(
            "/v1/workflows/confirmed",
            headers=headers,
            json={"confirmed": False},
        )
        allowed = client.post(
            "/v1/workflows/confirmed",
            headers=headers,
            json={"confirmed": True},
        )

    assert blocked.status_code == 403
    assert allowed.status_code == 200
