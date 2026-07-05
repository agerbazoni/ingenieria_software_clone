"""API routes para los endpoints de wells y forecast"""

from typing import List

from fastapi import APIRouter, Query, Depends

from modulo_apis.controllers import get_wells, get_forecast
from modulo_apis.schemas import Well, ForecastResponse

from modulo_apis.auth import verify_api_key

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    """Endpoint de healthcheck para validar estado."""
    return {"status": "ok"}


@router.get(
    "/api/v1/wells",
    response_model=List[Well],
    responses={
        403: {"description": "API Key inválida o ausente"},
        422: {"description": "Parámetro date_query con formato inválido"},
    },
    tags=["API v1"],
)
def wells(
    date_query: str = Query(..., description="Fecha de consulta (YYYY-MM-DD)"),
    _: str = Depends(verify_api_key),
) -> List[Well]:
    """Endpoint que retorna el listado de pozos."""
    return get_wells(date_query)


@router.get(
    "/api/v1/forecast",
    response_model=ForecastResponse,
    responses={
        403: {"description": "API Key inválida o ausente"},
        422: {"description": "Fecha mal formateada o rango de fechas incorrecto"},
    },
    tags=["API v1"],
)
def forecast(
    id_well: str = Query(..., description="Id del pozo"),
    date_start: str = Query(..., description="Fecha de inicio (YYYY-MM-DD)"),
    date_end: str = Query(..., description="Fecha de finalización (YYYY-MM-DD)"),
    _: str = Depends(verify_api_key),
) -> ForecastResponse:
    """Endpoint que retorna el pronóstico de producción."""
    return get_forecast(id_well, date_start, date_end)
