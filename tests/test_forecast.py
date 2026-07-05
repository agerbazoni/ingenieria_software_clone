"""Tests para el endpoint de pronóstico de producción."""

from fastapi.testclient import TestClient

from tests.support import VALID_API_KEY, get_valid_forecast

HEADERS = {"X-API-Key": VALID_API_KEY}


def test_forecast_returns_200(client: TestClient) -> None:
    """Testea que el endpoint de pronóstico devuelve un status code 200."""
    response = get_valid_forecast(client)
    assert response.status_code == 200


def test_forecast_response_structure(client: TestClient) -> None:
    """Testea que la respuesta del pronóstico tenga la estructura esperada."""
    response = get_valid_forecast(client)
    data = response.json()
    assert "id_well" in data
    assert "data" in data
    assert isinstance(data["data"], list)
    assert len(data["data"]) > 0


def test_forecast_entries_have_expected_fields(client: TestClient) -> None:
    """Testea que cada entrada del pronóstico contenga los campos de producción."""
    response = get_valid_forecast(client)
    for entry in response.json()["data"]:
        assert "date" in entry
        assert "prod_pet" in entry
        assert "prod_gas" in entry
        assert "prod_agua" in entry
        assert isinstance(entry["prod_pet"], float)


def test_forecast_id_well_matches_request(client: TestClient) -> None:
    """Testea que el 'id_well' en la respuesta coincida con el solicitado."""
    response = client.get(
        "/api/v1/forecast",
        params={
            "id_well": "POZO-002",
            "date_start": "2024-01-01",
            "date_end": "2024-02-01",
        },
        headers=HEADERS,
    )
    assert response.json()["id_well"] == "POZO-002"


def test_forecast_filters_by_date_range(client: TestClient) -> None:
    """Testea que el forecast devuelva solo entradas dentro del rango de fechas."""
    response = client.get(
        "/api/v1/forecast",
        params={
            "id_well": "POZO-001",
            "date_start": "2024-01-01",
            "date_end": "2024-01-01",
        },
        headers=HEADERS,
    )
    data = response.json()["data"]
    assert len(data) == 1
    assert data[0]["date"] == "2024-01-01"


def test_forecast_unknown_well_returns_404(client: TestClient) -> None:
    """Testea que un pozo desconocido retorne 404."""
    response = client.get(
        "/api/v1/forecast",
        params={
            "id_well": "POZO-999",
            "date_start": "2024-01-01",
            "date_end": "2024-02-01",
        },
        headers=HEADERS,
    )
    assert response.status_code == 404


def test_forecast_date_before_available_from_returns_422(client: TestClient) -> None:
    """Testea que una fecha anterior a available_from del pozo retorne 422."""
    response = client.get(
        "/api/v1/forecast",
        params={
            "id_well": "POZO-001",
            "date_start": "2000-01-01",
            "date_end": "2000-06-01",
        },
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_forecast_start_after_end_returns_422(client: TestClient) -> None:
    """Testea que 'date_start' posterior a 'date_end' retorne status 422."""
    response = client.get(
        "/api/v1/forecast",
        params={
            "id_well": "POZO-001",
            "date_start": "2024-06-01",
            "date_end": "2024-01-01",
        },
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_forecast_invalid_date_format_returns_422(client: TestClient) -> None:
    """Testea que un formato de fecha inválido retorne status 422."""
    response = client.get(
        "/api/v1/forecast",
        params={
            "id_well": "POZO-001",
            "date_start": "01/01/2024",
            "date_end": "2024-03-01",
        },
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_forecast_missing_params_returns_422(client: TestClient) -> None:
    """Testea que parámetros faltantes retornen status 422."""
    response = client.get(
        "/api/v1/forecast", params={"id_well": "POZO-001"}, headers=HEADERS
    )
    assert response.status_code == 422
