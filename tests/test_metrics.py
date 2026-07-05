"""Tests para la exposición de métricas Prometheus."""

from fastapi.testclient import TestClient

from tests.support import get_valid_forecast


def test_metrics_returns_prometheus_payload(client: TestClient) -> None:
    """Expone métricas Prometheus luego de procesar requests."""
    client.get("/health")
    response = get_valid_forecast(
        client,
        extra_headers={
            "X-Client-System": "grafana-smoke-test",
        },
    )
    assert response.status_code == 200

    metrics_response = client.get("/metrics")
    assert metrics_response.status_code == 200
    assert "text/plain" in metrics_response.headers["content-type"]
    body = metrics_response.text
    assert "api_http_requests_total" in body
    assert "api_forecast_requests_total" in body
    assert 'client_system="grafana-smoke-test"' in body
