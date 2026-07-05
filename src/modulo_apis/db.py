"""Conexión al data warehouse (PostgreSQL)."""

import os
from typing import Any

import psycopg2


def get_warehouse_connection() -> Any:
    """Abre y retorna una conexión al warehouse PostgreSQL."""
    return psycopg2.connect(
        host=os.getenv("WAREHOUSE_HOST", "warehouse"),
        port=int(os.getenv("WAREHOUSE_PORT", "5432")),
        dbname=os.getenv("WAREHOUSE_DB", "warehouse"),
        user=os.getenv("WAREHOUSE_USER", "warehouse"),
        password=os.getenv("WAREHOUSE_PASSWORD", "warehouse_dev"),
    )
