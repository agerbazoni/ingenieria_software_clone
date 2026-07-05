"""Tests para el endpoint de healthcheck."""

from fastapi.testclient import TestClient


def test_health_returns_ok(client: TestClient) -> None:
    """Testea que el healthcheck responda status 200 y el JSON esperado."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
