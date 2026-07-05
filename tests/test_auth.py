"""Tests para la autenticación de la API.

Verifica el header X-API-Key en las rutas protegidas.
"""

import pytest
from fastapi.testclient import TestClient
from modulo_apis.auth import VALID_API_KEY as VALID_KEY

VALID_WELLS_PARAMS = {"date_query": "2024-01-01"}
VALID_FORECAST_PARAMS = {
    "id_well": "POZO-001",
    "date_start": "2024-01-01",
    "date_end": "2024-03-01",
}

PROTECTED_ENDPOINTS = [
    ("/api/v1/wells", VALID_WELLS_PARAMS),
    ("/api/v1/forecast", VALID_FORECAST_PARAMS),
]


@pytest.mark.parametrize("path,params", PROTECTED_ENDPOINTS)
def test_valid_api_key_returns_200(client: TestClient, path: str, params: dict) -> None:
    """API Key válida permite el acceso a los endpoints protegidos."""
    response = client.get(path, params=params, headers={"X-API-Key": VALID_KEY})
    assert response.status_code == 200


@pytest.mark.parametrize("path,params", PROTECTED_ENDPOINTS)
def test_missing_api_key_returns_403(
    client: TestClient, path: str, params: dict
) -> None:
    """Ausencia del header X-API-Key devuelve 403 Forbidden."""
    response = client.get(path, params=params)
    assert response.status_code == 403


@pytest.mark.parametrize("path,params", PROTECTED_ENDPOINTS)
def test_invalid_api_key_returns_403(
    client: TestClient, path: str, params: dict
) -> None:
    """API Key inválida devuelve 403 Forbidden."""
    response = client.get(
        path, params=params, headers={"X-API-Key": "clave-incorrecta"}
    )
    assert response.status_code == 403


@pytest.mark.parametrize("path,params", PROTECTED_ENDPOINTS)
def test_empty_api_key_returns_403(client: TestClient, path: str, params: dict) -> None:
    """Header X-API-Key vacío devuelve 403 Forbidden."""
    response = client.get(path, params=params, headers={"X-API-Key": ""})
    assert response.status_code == 403
