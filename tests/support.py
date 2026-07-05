"""Helpers compartidos para tests de la API."""

from fastapi.testclient import TestClient
from httpx import Response
from modulo_apis.auth import VALID_API_KEY

VALID_FORECAST_PARAMS = {
    "id_well": "POZO-001",
    "date_start": "2024-01-01",
    "date_end": "2024-03-01",
}


def get_valid_forecast(
    client: TestClient, *, extra_headers: dict[str, str] | None = None
) -> Response:
    """Ejecuta un request válido contra el endpoint de forecast."""
    headers = {"X-API-Key": VALID_API_KEY}
    if extra_headers:
        headers.update(extra_headers)
    response: Response = client.get(
        "/api/v1/forecast",
        params=VALID_FORECAST_PARAMS,
        headers=headers,
    )
    return response
