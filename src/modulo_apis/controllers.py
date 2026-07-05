"""Controladores para las rutas de la API — consultan la capa gold del warehouse."""

from datetime import datetime, date

from fastapi import HTTPException

from modulo_apis.db import get_warehouse_connection
from modulo_apis.schemas import Well, ForecastEntry, ForecastResponse

DATE_FORMAT = "%Y-%m-%d"


def parse_date(date_str: str, field_name: str) -> date:
    """
    Parsea un string de fecha en formato YYYY-MM-DD.
    Lanza HTTP 422 con mensaje claro si el formato es inválido.
    """
    try:
        return datetime.strptime(date_str, DATE_FORMAT).date()
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=(
                f"El campo '{field_name}' tiene un formato de fecha inválido. "
                f"Se esperaba YYYY-MM-DD, se recibió: '{date_str}'"
            ),
        ) from exc


def get_wells(date_query: str) -> list[Well]:
    """
    Devuelve lista de pozos disponibles cuya fecha de ingreso >= date_query,
    consultando gold.dim_pozo.
    """
    query_date = parse_date(date_query, "date_query")

    with get_warehouse_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT sigla
                FROM gold.dim_pozo
                WHERE fechadeingreso >= %s
                ORDER BY sigla
                """,
                (query_date,),
            )
            rows = cur.fetchall()

    return [Well(id_well=row[0]) for row in rows]


def get_forecast(id_well: str, date_start: str, date_end: str) -> ForecastResponse:
    """
    Devuelve una serie temporal de producción para un pozo dado,
    consultando gold.fact_produccion JOIN gold.dim_pozo.
    """
    start = parse_date(date_start, "date_start")
    end = parse_date(date_end, "date_end")

    if start > end:
        raise HTTPException(
            status_code=422,
            detail=(
                f"'date_start' ({date_start}) no puede ser posterior"
                f" a 'date_end' ({date_end})."
            ),
        )

    with get_warehouse_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT fechadeingreso FROM gold.dim_pozo WHERE sigla = %s",
                (id_well,),
            )
            row = cur.fetchone()

            if not row:
                raise HTTPException(status_code=404, detail="Pozo no encontrado")

            available_from = row[0]

            if start < available_from:
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"El pozo {id_well} no estaba disponible "
                        f"en la fecha solicitada."
                    ),
                )

            cur.execute(
                """
                SELECT fp.periodo, fp.prod_pet, fp.prod_gas, fp.prod_agua
                FROM gold.fact_produccion fp
                JOIN gold.dim_pozo dp ON dp.pozo_sk = fp.pozo_sk
                WHERE dp.sigla = %s
                  AND fp.periodo BETWEEN %s AND %s
                ORDER BY fp.periodo
                """,
                (id_well, start, end),
            )
            rows = cur.fetchall()

    if not rows:
        raise HTTPException(
            status_code=404,
            detail=f"No hay datos de forecast para el pozo {id_well}",
        )

    data = [
        ForecastEntry(
            date=row[0].strftime(DATE_FORMAT),
            prod_pet=float(row[1] or 0),
            prod_gas=float(row[2] or 0),
            prod_agua=float(row[3] or 0),
        )
        for row in rows
    ]

    return ForecastResponse(id_well=id_well, data=data)
