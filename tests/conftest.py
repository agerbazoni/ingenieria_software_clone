"""Configuración general de tests y fixtures compartidas."""

from datetime import date
from typing import Any, Generator
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

WELLS_DATA: list[tuple[str, date]] = [
    ("POZO-001", date(2005, 1, 1)),
    ("POZO-002", date(2010, 6, 15)),
    ("POZO-003", date(2018, 3, 10)),
    ("POZO-004", date(1995, 7, 20)),
    ("POZO-005", date(1998, 11, 5)),
    ("POZO-006", date(1997, 11, 5)),
]

FORECAST_DATA: dict[str, list[tuple[date, float, float, float]]] = {
    "POZO-001": [
        (date(2024, 1, 1), 100.0, 50.0, 10.0),
        (date(2024, 2, 1), 95.0, 48.0, 11.0),
    ],
    "POZO-002": [
        (date(2024, 1, 1), 120.0, 60.0, 15.0),
        (date(2024, 2, 1), 110.0, 55.0, 14.0),
    ],
    "POZO-003": [
        (date(2024, 1, 1), 90.0, 45.0, 8.0),
        (date(2024, 2, 1), 85.5, 42.0, 9.0),
    ],
}


def _build_mock_cursor(
    wells: list[tuple[str, date]] | None = None,
    forecasts: dict[str, list[tuple[date, float, float, float]]] | None = None,
) -> MagicMock:
    """Crea un cursor mock que simula las queries a la capa gold."""
    _wells: list[tuple[str, date]] = wells if wells is not None else WELLS_DATA
    _forecasts: dict[str, list[tuple[date, float, float, float]]] = (
        forecasts if forecasts is not None else FORECAST_DATA
    )

    def fake_execute(query: str, params: tuple[Any, ...] | None = None) -> None:
        q = query.strip().upper()

        if "FROM GOLD.DIM_POZO" in q and "WHERE FECHADEINGRESO" in q:
            query_date = params[0]  # type: ignore[index]
            cursor.fetchall_result = [
                (sigla,) for sigla, fecha in _wells if fecha >= query_date
            ]
        elif "FECHADEINGRESO FROM GOLD.DIM_POZO" in q:
            sigla = params[0]  # type: ignore[index]
            match = [(s, f) for s, f in _wells if s == sigla]
            cursor.fetchone_result = (match[0][1],) if match else None
        elif "FROM GOLD.FACT_PRODUCCION" in q:
            sigla = params[0]  # type: ignore[index]
            start = params[1]  # type: ignore[index]
            end = params[2]  # type: ignore[index]
            entries = _forecasts.get(sigla, [])
            cursor.fetchall_result = [row for row in entries if start <= row[0] <= end]
        else:
            cursor.fetchall_result = []
            cursor.fetchone_result = None

    cursor = MagicMock()
    cursor.execute = fake_execute
    cursor.fetchall = lambda: cursor.fetchall_result
    cursor.fetchone = lambda: cursor.fetchone_result
    cursor.fetchall_result = []
    cursor.fetchone_result = None
    return cursor


def _mock_get_warehouse_connection() -> MagicMock:
    cursor = _build_mock_cursor()
    conn = MagicMock()
    conn.cursor.return_value.__enter__ = lambda self: cursor
    conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
    conn.__enter__ = lambda self: conn
    conn.__exit__ = MagicMock(return_value=False)
    return conn


@pytest.fixture(autouse=True)
def _mock_db() -> Generator[None, None, None]:
    with patch(
        "modulo_apis.controllers.get_warehouse_connection",
        side_effect=_mock_get_warehouse_connection,
    ):
        yield


@pytest.fixture
def client() -> TestClient:
    """Fixture que provee un cliente de pruebas de FastAPI."""
    from main import app

    return TestClient(app)
