"""DAG de promoción Silver a Gold: modelo estrella."""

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


# ── DDL ─────────────────────────────────────────────────────────

DIM_TIEMPO_DDL = """
CREATE TABLE IF NOT EXISTS gold.dim_tiempo (
    periodo     date        PRIMARY KEY,
    anio        smallint    NOT NULL,
    mes         smallint    NOT NULL,
    trimestre   smallint    NOT NULL,
    semestre    smallint    NOT NULL,
    nombre_mes  text        NOT NULL
)
"""

DIM_POZO_DDL = """
CREATE TABLE IF NOT EXISTS gold.dim_pozo (
    pozo_sk             serial      PRIMARY KEY,
    idpozo              integer     NOT NULL UNIQUE,
    sigla               text,
    formprod            text,
    profundidad         numeric(10,2),
    cota                numeric(10,2),
    coordenadax         double precision,
    coordenaday         double precision,
    clasificacion       text,
    subclasificacion    text,
    tipo_reservorio     text,
    subtipo_reservorio  text,
    pet_inicial         numeric(18,4),
    gas_inicial         numeric(18,4),
    agua_inicial        numeric(18,4),
    fechadeingreso      date,
    gasplus             text
)
"""

DIM_EMPRESA_DDL = """
CREATE TABLE IF NOT EXISTS gold.dim_empresa (
    empresa_sk  serial  PRIMARY KEY,
    idempresa   text    NOT NULL UNIQUE,
    empresa     text,
    sigla       text
)
"""

DIM_UBICACION_DDL = """
CREATE TABLE IF NOT EXISTS gold.dim_ubicacion (
    ubicacion_sk            serial  PRIMARY KEY,
    cuenca                  text,
    provincia               text,
    areapermisoconcesion    text,
    areayacimiento          text
)
"""

DIM_FORMACION_DDL = """
CREATE TABLE IF NOT EXISTS gold.dim_formacion (
    formacion_sk    serial  PRIMARY KEY,
    formacion       text,
    formprod        text
)
"""

FACT_DDL = """
CREATE TABLE IF NOT EXISTS gold.fact_produccion (
    pozo_sk          integer,
    empresa_sk       integer,
    ubicacion_sk     integer,
    formacion_sk     integer,
    periodo          date        NOT NULL,
    prod_pet         numeric(18,4),
    prod_gas         numeric(18,4),
    prod_agua        numeric(18,4),
    iny_agua         numeric(18,4),
    iny_gas          numeric(18,4),
    iny_co2          numeric(18,4),
    iny_otro         numeric(18,4),
    tef              numeric(18,4),
    vida_util        numeric(18,4),
    tipoextraccion   text,
    tipoestado       text,
    tipopozo         text,
    tipo_de_recurso  text,
    sub_tipo_recurso text,
    proyecto         text
)
"""

# ── INSERT dimensiones ──────────────────────────────────────────

DIM_TIEMPO_INSERT = """
INSERT INTO gold.dim_tiempo (
    periodo, anio, mes, trimestre, semestre, nombre_mes
)
SELECT DISTINCT
    periodo,
    anio,
    mes,
    CEIL(mes / 3.0)::smallint,
    CASE WHEN mes <= 6 THEN 1 ELSE 2 END::smallint,
    TRIM(TO_CHAR(periodo, 'Month'))
FROM silver.produccion
"""

DIM_POZO_INSERT = """
INSERT INTO gold.dim_pozo (
    idpozo, sigla, formprod, profundidad, cota,
    coordenadax, coordenaday,
    clasificacion, subclasificacion,
    tipo_reservorio, subtipo_reservorio,
    pet_inicial, gas_inicial, agua_inicial,
    fechadeingreso, gasplus
)
SELECT
    idpozo, sigla, formprod, profundidad, cota,
    coordenadax, coordenaday,
    clasificacion, subclasificacion,
    tipo_reservorio, subtipo_reservorio,
    pet_inicial, gas_inicial, agua_inicial,
    fechadeingreso, gasplus
FROM silver.pozos
"""

DIM_POZO_FILL = """
INSERT INTO gold.dim_pozo (
    idpozo, sigla, formprod, profundidad,
    coordenadax, coordenaday,
    clasificacion, subclasificacion
)
SELECT DISTINCT ON (sp.idpozo)
    sp.idpozo, sp.sigla, sp.formprod, sp.profundidad,
    sp.coordenadax, sp.coordenaday,
    sp.clasificacion, sp.subclasificacion
FROM silver.produccion sp
WHERE NOT EXISTS (
    SELECT 1 FROM gold.dim_pozo dp
    WHERE dp.idpozo = sp.idpozo
)
ORDER BY sp.idpozo, sp.anio DESC, sp.mes DESC
"""

DIM_EMPRESA_INSERT = """
INSERT INTO gold.dim_empresa (idempresa, empresa, sigla)
SELECT DISTINCT ON (idempresa)
    idempresa, empresa, sigla
FROM silver.produccion
WHERE idempresa IS NOT NULL
ORDER BY idempresa, anio DESC, mes DESC
"""

DIM_UBICACION_INSERT = """
INSERT INTO gold.dim_ubicacion (
    cuenca, provincia,
    areapermisoconcesion, areayacimiento
)
SELECT DISTINCT
    cuenca, provincia,
    areapermisoconcesion, areayacimiento
FROM silver.produccion
"""

DIM_FORMACION_INSERT = """
INSERT INTO gold.dim_formacion (formacion, formprod)
SELECT DISTINCT formacion, formprod
FROM silver.produccion
WHERE formacion IS NOT NULL OR formprod IS NOT NULL
"""

# ── INSERT fact ─────────────────────────────────────────────────

FACT_INSERT = """
INSERT INTO gold.fact_produccion (
    pozo_sk, empresa_sk, ubicacion_sk, formacion_sk,
    periodo,
    prod_pet, prod_gas, prod_agua,
    iny_agua, iny_gas, iny_co2, iny_otro,
    tef, vida_util,
    tipoextraccion, tipoestado, tipopozo,
    tipo_de_recurso, sub_tipo_recurso, proyecto
)
SELECT
    dp.pozo_sk,
    de.empresa_sk,
    du.ubicacion_sk,
    df.formacion_sk,
    sp.periodo,
    sp.prod_pet, sp.prod_gas, sp.prod_agua,
    sp.iny_agua, sp.iny_gas, sp.iny_co2, sp.iny_otro,
    sp.tef, sp.vida_util,
    sp.tipoextraccion, sp.tipoestado, sp.tipopozo,
    sp.tipo_de_recurso, sp.sub_tipo_recurso, sp.proyecto
FROM silver.produccion sp
LEFT JOIN gold.dim_pozo dp
    ON sp.idpozo = dp.idpozo
LEFT JOIN gold.dim_empresa de
    ON sp.idempresa = de.idempresa
LEFT JOIN gold.dim_ubicacion du
    ON sp.cuenca IS NOT DISTINCT FROM du.cuenca
    AND sp.provincia IS NOT DISTINCT FROM du.provincia
    AND sp.areapermisoconcesion
        IS NOT DISTINCT FROM du.areapermisoconcesion
    AND sp.areayacimiento
        IS NOT DISTINCT FROM du.areayacimiento
LEFT JOIN gold.dim_formacion df
    ON sp.formacion IS NOT DISTINCT FROM df.formacion
    AND sp.formprod IS NOT DISTINCT FROM df.formprod
"""


@dag(
    dag_id="energy_gold",
    description="Construye modelo estrella en gold desde silver.",
    schedule=None,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["warehouse", "medallion", "gold", "energy"],
)
def energy_gold() -> None:
    """Transforma silver en modelo estrella gold."""

    @task()
    def ensure_gold_tables() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE SCHEMA IF NOT EXISTS gold")
                cur.execute(DIM_TIEMPO_DDL)
                cur.execute(DIM_POZO_DDL)
                cur.execute(DIM_EMPRESA_DDL)
                cur.execute(DIM_UBICACION_DDL)
                cur.execute(DIM_FORMACION_DDL)
                cur.execute(FACT_DDL)

    @task()
    def load_dim_tiempo() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE gold.dim_tiempo")
                cur.execute(DIM_TIEMPO_INSERT)
                print(f"dim_tiempo: {cur.rowcount} periodos")

    @task()
    def load_dim_pozo() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE gold.dim_pozo RESTART IDENTITY")
                cur.execute(DIM_POZO_INSERT)
                base = cur.rowcount
                cur.execute(DIM_POZO_FILL)
                extra = cur.rowcount
        print(f"dim_pozo: {base + extra} ({base} + {extra})")

    @task()
    def load_dim_empresa() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE gold.dim_empresa RESTART IDENTITY")
                cur.execute(DIM_EMPRESA_INSERT)
                print(f"dim_empresa: {cur.rowcount} empresas")

    @task()
    def load_dim_ubicacion() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE gold.dim_ubicacion RESTART IDENTITY")
                cur.execute(DIM_UBICACION_INSERT)
                print(f"dim_ubicacion: {cur.rowcount} ubicaciones")

    @task()
    def load_dim_formacion() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE gold.dim_formacion RESTART IDENTITY")
                cur.execute(DIM_FORMACION_INSERT)
                print(f"dim_formacion: {cur.rowcount} formaciones")

    @task()
    def load_fact_produccion() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE gold.fact_produccion")
                cur.execute(FACT_INSERT)
                print(f"fact_produccion: {cur.rowcount} filas")

    tables = ensure_gold_tables()

    dim_t = load_dim_tiempo()
    dim_p = load_dim_pozo()
    dim_e = load_dim_empresa()
    dim_u = load_dim_ubicacion()
    dim_f = load_dim_formacion()
    fact = load_fact_produccion()

    tables.set_downstream(dim_t)
    tables.set_downstream(dim_p)
    tables.set_downstream(dim_e)
    tables.set_downstream(dim_u)
    tables.set_downstream(dim_f)

    dim_t.set_downstream(fact)
    dim_p.set_downstream(fact)
    dim_e.set_downstream(fact)
    dim_u.set_downstream(fact)
    dim_f.set_downstream(fact)


energy_gold()
