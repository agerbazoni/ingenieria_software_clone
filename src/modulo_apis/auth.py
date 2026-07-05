"""Módulo de autenticación para validar el header X-API-Key en las rutas de FastAPI."""

import os

from fastapi import Security, HTTPException
from fastapi.security import APIKeyHeader

API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)

VALID_API_KEY = os.environ["API_KEY"]


def verify_api_key(api_key: str = Security(API_KEY_HEADER)) -> str:
    """
    Dependencia reutilizable que valida el header X-API-Key.
    Si la key es inválida o está ausente, lanza HTTP 403 Forbidden.
    """
    if api_key != VALID_API_KEY:
        raise HTTPException(
            status_code=403,
            detail="Forbidden: API Key inválida o faltante en el header.",
        )
    return api_key
