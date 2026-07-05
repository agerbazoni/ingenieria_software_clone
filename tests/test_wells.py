"""Tests para el endpoint de listado de pozos."""

from fastapi.testclient import TestClient
from modulo_apis.auth import VALID_API_KEY as VALID_KEY

HEADERS = {"X-API-Key": VALID_KEY}


def test_wells_returns_200(client: TestClient) -> None:
    """Testea que el endpoint de pozos responda con un status 200 (OK)."""
    response = client.get(
        "/api/v1/wells", params={"date_query": "2024-01-01"}, headers=HEADERS
    )
    assert response.status_code == 200


def test_wells_returns_list(client: TestClient) -> None:
    """Testea que la respuesta de pozos sea una lista y no esté vacía."""
    response = client.get(
        "/api/v1/wells", params={"date_query": "1990-01-01"}, headers=HEADERS
    )
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0


def test_wells_items_have_id_well(client: TestClient) -> None:
    """Testea que cada pozo en la respuesta contenga el campo 'id_well'."""
    response = client.get(
        "/api/v1/wells", params={"date_query": "2024-01-01"}, headers=HEADERS
    )
    for well in response.json():
        assert "id_well" in well
        assert isinstance(well["id_well"], str)


def test_wells_returns_pozos_available_from_query_date(client: TestClient) -> None:
    """Testea que solo se devuelvan pozos cuyo available_from >= date_query."""
    response = client.get(
        "/api/v1/wells", params={"date_query": "2005-01-01"}, headers=HEADERS
    )
    ids = [w["id_well"] for w in response.json()]
    assert "POZO-001" in ids
    assert "POZO-002" in ids
    assert "POZO-003" in ids


def test_wells_excludes_pozos_before_query_date(client: TestClient) -> None:
    """Testea que no se devuelvan pozos con available_from anterior a date_query."""
    response = client.get(
        "/api/v1/wells", params={"date_query": "2005-01-01"}, headers=HEADERS
    )
    ids = [w["id_well"] for w in response.json()]
    assert "POZO-004" not in ids
    assert "POZO-005" not in ids


def test_wells_late_date_returns_fewer_results(client: TestClient) -> None:
    """Testea que una fecha más tardía devuelva menos pozos."""
    response = client.get(
        "/api/v1/wells", params={"date_query": "2018-01-01"}, headers=HEADERS
    )
    ids = [w["id_well"] for w in response.json()]
    assert "POZO-003" in ids
    assert len(ids) == 1


def test_wells_missing_date_query_returns_422(client: TestClient) -> None:
    """Testea que sin 'date_query' se retorne un status 422."""
    response = client.get("/api/v1/wells", headers=HEADERS)
    assert response.status_code == 422


def test_wells_invalid_date_format_returns_422(client: TestClient) -> None:
    """Testea que formato de fecha inválido retorne un status 422."""
    response = client.get(
        "/api/v1/wells", params={"date_query": "01-01-2024"}, headers=HEADERS
    )
    assert response.status_code == 422
