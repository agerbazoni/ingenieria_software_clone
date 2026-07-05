"""Schemas para los endpoints de wells y forecast"""

from typing import List
from pydantic import BaseModel


class Well(BaseModel):
    """Schema para el listado de pozos."""

    id_well: str


class ForecastEntry(BaseModel):
    """Schema para la entrada de pronóstico temporal."""

    date: str
    prod_pet: float
    prod_gas: float
    prod_agua: float


class ForecastResponse(BaseModel):
    """Schema para la respuesta completa del pronóstico."""

    id_well: str
    data: List[ForecastEntry]
