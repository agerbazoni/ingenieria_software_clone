"""DAG de promoción Bronze a Silver: limpieza y tipado."""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any

from airflow.decorators import dag, task

DEFAULT_ARGS = {
    "owner": "data-engineering",
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=30),
}


def _warehouse_connection() -> Any:
    import psycopg2

    return psycopg2.connect(
        host=os.getenv("WAREHOUSE_HOST", "warehouse"),
        port=int(os.getenv("WAREHOUSE_PORT", "5432")),
        dbname=os.getenv("WAREHOUSE_DB", "warehouse"),
        user=os.getenv("WAREHOUSE_USER", "warehouse"),
        password=os.getenv("WAREHOUSE_PASSWORD", "warehouse_dev"),
    )


PRODUCCION_DDL = """
CREATE TABLE IF NOT EXISTS silver.produccion (
    idpozo          integer     NOT NULL,
    anio            smallint    NOT NULL,
    mes             smallint    NOT NULL,
    periodo         date        NOT NULL,
    idempresa       text,
    empresa         text,
    sigla           text,
    prod_pet        numeric(18,4),
    prod_gas        numeric(18,4),
    prod_agua       numeric(18,4),
    iny_agua        numeric(18,4),
    iny_gas         numeric(18,4),
    iny_co2         numeric(18,4),
    iny_otro        numeric(18,4),
    tef             numeric(18,4),
    vida_util       numeric(18,4),
    tipoextraccion  text,
    tipoestado      text,
    tipopozo        text,
    observaciones   text,
    fechaingreso    date,
    rectificado     boolean,
    habilitado      boolean,
    formprod        text,
    profundidad     numeric(10,2),
    formacion       text,
    cuenca          text,
    provincia       text,
    areapermisoconcesion   text,
    areayacimiento         text,
    coordenadax     double precision,
    coordenaday     double precision,
    tipo_de_recurso text,
    proyecto        text,
    clasificacion   text,
    subclasificacion text,
    sub_tipo_recurso text,
    fecha_data      date,
    _load_date      date        NOT NULL,
    _loaded_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (idpozo, anio, mes)
)
"""

POZOS_DDL = """
CREATE TABLE IF NOT EXISTS silver.pozos (
    idpozo              integer     NOT NULL,
    sigla               text,
    formprod             text,
    idempresa           text,
    areapermisoconcesion text,
    areayacimiento      text,
    cuenca              text,
    provincia           text,
    coordenadax         double precision,
    coordenaday         double precision,
    cota                numeric(10,2),
    profundidad         numeric(10,2),
    pet_inicial         numeric(18,4),
    gas_inicial         numeric(18,4),
    agua_inicial        numeric(18,4),
    tipo_reservorio     text,
    subtipo_reservorio  text,
    clasificacion       text,
    subclasificacion    text,
    fechadeingreso      date,
    petroleo            numeric(18,4),
    gas                 numeric(18,4),
    agua                numeric(18,4),
    periodo             numeric(18,4),
    gasplus             text,
    fecha_data          text,
    _load_date          date        NOT NULL,
    _loaded_at          timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (idpozo)
)
"""

PRODUCCION_INSERT = """
INSERT INTO silver.produccion (
    idpozo, anio, mes, periodo,
    idempresa, empresa, sigla,
    prod_pet, prod_gas, prod_agua,
    iny_agua, iny_gas, iny_co2, iny_otro,
    tef, vida_util,
    tipoextraccion, tipoestado, tipopozo,
    observaciones, fechaingreso,
    rectificado, habilitado,
    formprod, profundidad, formacion,
    cuenca, provincia,
    areapermisoconcesion, areayacimiento,
    coordenadax, coordenaday,
    tipo_de_recurso, proyecto,
    clasificacion, subclasificacion,
    sub_tipo_recurso, fecha_data,
    _load_date
)
SELECT DISTINCT ON (idpozo::integer, anio::smallint, mes::smallint)
    idpozo::integer,
    anio::smallint,
    mes::smallint,
    make_date(anio::int, mes::int, 1),
    NULLIF(TRIM(idempresa), ''),
    NULLIF(TRIM(empresa), ''),
    NULLIF(TRIM(sigla), ''),
    NULLIF(prod_pet, '')::numeric(18,4),
    NULLIF(prod_gas, '')::numeric(18,4),
    NULLIF(prod_agua, '')::numeric(18,4),
    NULLIF(iny_agua, '')::numeric(18,4),
    NULLIF(iny_gas, '')::numeric(18,4),
    NULLIF(iny_co2, '')::numeric(18,4),
    NULLIF(iny_otro, '')::numeric(18,4),
    NULLIF(tef, '')::numeric(18,4),
    NULLIF(vida_util, '')::numeric(18,4),
    NULLIF(TRIM(tipoextraccion), ''),
    NULLIF(TRIM(tipoestado), ''),
    NULLIF(TRIM(tipopozo), ''),
    NULLIF(TRIM(observaciones), ''),
    NULLIF(TRIM(fechaingreso), '')::date,
    NULLIF(TRIM(rectificado), '')::boolean,
    NULLIF(TRIM(habilitado), '')::boolean,
    NULLIF(TRIM(formprod), ''),
    NULLIF(profundidad, '')::numeric(10,2),
    LOWER(NULLIF(TRIM(formacion), '')),
    NULLIF(TRIM(cuenca), ''),
    NULLIF(TRIM(provincia), ''),
    NULLIF(TRIM(areapermisoconcesion), ''),
    NULLIF(TRIM(areayacimiento), ''),
    NULLIF(coordenadax, '')::double precision,
    NULLIF(coordenaday, '')::double precision,
    NULLIF(TRIM(tipo_de_recurso), ''),
    NULLIF(TRIM(proyecto), ''),
    NULLIF(TRIM(clasificacion), ''),
    NULLIF(TRIM(subclasificacion), ''),
    NULLIF(TRIM(sub_tipo_recurso), ''),
    NULLIF(TRIM(fecha_data), '')::date,
    _load_date
FROM bronze.raw_produccion_no_convencional
WHERE _load_date = (
    SELECT MAX(_load_date)
    FROM bronze.raw_produccion_no_convencional
)
  AND idpozo IS NOT NULL
  AND anio IS NOT NULL
  AND mes IS NOT NULL
ORDER BY idpozo::integer, anio::smallint, mes::smallint,
         _loaded_at DESC
"""

POZOS_INSERT = """
INSERT INTO silver.pozos (
    idpozo, sigla, formprod, idempresa,
    areapermisoconcesion, areayacimiento,
    cuenca, provincia,
    coordenadax, coordenaday,
    cota, profundidad,
    pet_inicial, gas_inicial, agua_inicial,
    tipo_reservorio, subtipo_reservorio,
    clasificacion, subclasificacion,
    fechadeingreso,
    petroleo, gas, agua, periodo,
    gasplus, fecha_data,
    _load_date
)
SELECT DISTINCT ON (idpozo::integer)
    idpozo::integer,
    NULLIF(TRIM(sigla), ''),
    NULLIF(TRIM(formprod), ''),
    NULLIF(TRIM(idempresa), ''),
    NULLIF(TRIM(areapermisoconcesion), ''),
    NULLIF(TRIM(areayacimiento), ''),
    NULLIF(TRIM(cuenca), ''),
    NULLIF(TRIM(provincia), ''),
    NULLIF(coordenadax, '')::double precision,
    NULLIF(coordenaday, '')::double precision,
    NULLIF(cota, '')::numeric(10,2),
    NULLIF(profundidad, '')::numeric(10,2),
    NULLIF(pet_inicial, '')::numeric(18,4),
    NULLIF(gas_inicial, '')::numeric(18,4),
    NULLIF(agua_inicial, '')::numeric(18,4),
    NULLIF(TRIM(tipo_reservorio), ''),
    NULLIF(TRIM(subtipo_reservorio), ''),
    NULLIF(TRIM(clasificacion), ''),
    NULLIF(TRIM(subclasificacion), ''),
    NULLIF(TRIM(fechadeingreso), '')::date,
    NULLIF(petroleo, '')::numeric(18,4),
    NULLIF(gas, '')::numeric(18,4),
    NULLIF(agua, '')::numeric(18,4),
    NULLIF(periodo, '')::numeric(18,4),
    NULLIF(TRIM(gasplus), ''),
    NULLIF(TRIM(fecha_data), ''),
    _load_date
FROM bronze.raw_listado_pozos
WHERE _load_date = (
    SELECT MAX(_load_date) FROM bronze.raw_listado_pozos
)
  AND idpozo IS NOT NULL
ORDER BY idpozo::integer, _loaded_at DESC
"""


@dag(
    dag_id="energy_silver",
    description="Promueve datos de bronze a silver.",
    schedule=None,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["warehouse", "medallion", "silver", "energy"],
)
def energy_silver() -> None:
    """Limpia y tipa datos de bronze a silver."""

    @task()
    def ensure_silver_tables() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(PRODUCCION_DDL)
                cur.execute(POZOS_DDL)

    @task()
    def promote_produccion() -> dict[str, Any]:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE silver.produccion")
                cur.execute(PRODUCCION_INSERT)
                row_count = cur.rowcount
        print(f"Silver produccion: {row_count} filas")
        return {"table": "silver.produccion", "rows": row_count}

    @task()
    def promote_pozos() -> dict[str, Any]:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE silver.pozos")
                cur.execute(POZOS_INSERT)
                row_count = cur.rowcount
        print(f"Silver pozos: {row_count} filas")
        return {"table": "silver.pozos", "rows": row_count}

    tables = ensure_silver_tables()
    prod = promote_produccion()
    pozos = promote_pozos()
    tables.set_downstream(prod)
    tables.set_downstream(pozos)


energy_silver()
