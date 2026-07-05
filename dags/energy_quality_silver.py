"""DAG de calidad de datos: checks sobre Silver."""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any

from airflow.decorators import dag, task

DEFAULT_ARGS = {
    "owner": "data-engineering",
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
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


QUALITY_DDL = """
CREATE TABLE IF NOT EXISTS gold.data_quality_results (
    check_id        serial      PRIMARY KEY,
    check_ts        timestamptz NOT NULL DEFAULT now(),
    dimension       text        NOT NULL,
    check_name      text        NOT NULL,
    target_table    text        NOT NULL,
    passed          boolean     NOT NULL,
    rows_failed     integer     NOT NULL DEFAULT 0
)
"""

SILVER_CHECKS: list[dict[str, str]] = [
    {
        "dimension": "schema",
        "name": "silver_produccion_required_cols",
        "table": "silver.produccion",
        "sql": """
SELECT COUNT(*) FROM (
    VALUES ('idpozo'),('anio'),('mes'),('periodo'),
           ('prod_pet'),('prod_gas'),('prod_agua'),
           ('empresa'),('cuenca'),('provincia')
) AS expected(col)
WHERE col NOT IN (
    SELECT column_name
    FROM information_schema.columns
    WHERE table_schema = 'silver'
      AND table_name = 'produccion'
)""",
    },
    {
        "dimension": "schema",
        "name": "silver_pozos_required_cols",
        "table": "silver.pozos",
        "sql": """
SELECT COUNT(*) FROM (
    VALUES ('idpozo'),('sigla'),('cuenca'),
           ('provincia'),('coordenadax'),('coordenaday')
) AS expected(col)
WHERE col NOT IN (
    SELECT column_name
    FROM information_schema.columns
    WHERE table_schema = 'silver'
      AND table_name = 'pozos'
)""",
    },
    {
        "dimension": "completeness",
        "name": "silver_produccion_pk_not_null",
        "table": "silver.produccion",
        "sql": """
SELECT COUNT(*) FROM silver.produccion
WHERE idpozo IS NULL OR anio IS NULL OR mes IS NULL""",
    },
    {
        "dimension": "completeness",
        "name": "silver_pozos_pk_not_null",
        "table": "silver.pozos",
        "sql": """
SELECT COUNT(*) FROM silver.pozos WHERE idpozo IS NULL""",
    },
    {
        "dimension": "validity",
        "name": "silver_produccion_mes_range",
        "table": "silver.produccion",
        "sql": """
SELECT COUNT(*) FROM silver.produccion
WHERE mes < 1 OR mes > 12""",
    },
    {
        "dimension": "validity",
        "name": "silver_produccion_anio_range",
        "table": "silver.produccion",
        "sql": """
SELECT COUNT(*) FROM silver.produccion
WHERE anio < 2000 OR anio > 2030""",
    },
    {
        "dimension": "validity",
        "name": "silver_produccion_no_large_negative",
        "table": "silver.produccion",
        "sql": """
SELECT COUNT(*) FROM silver.produccion
WHERE prod_pet < -100 OR prod_gas < -100 OR prod_agua < -100""",
    },
]


def _run_checks(checks: list[dict[str, str]], conn: Any) -> list[str]:
    failed: list[str] = []
    with conn.cursor() as cur:
        for chk in checks:
            cur.execute(chk["sql"])
            row = cur.fetchone()
            violations = row[0] if row else 0
            passed = violations == 0
            cur.execute(
                "INSERT INTO gold.data_quality_results"
                " (dimension, check_name, target_table,"
                "  passed, rows_failed)"
                " VALUES (%s, %s, %s, %s, %s)",
                (
                    chk["dimension"],
                    chk["name"],
                    chk["table"],
                    passed,
                    violations,
                ),
            )
            tag = "OK" if passed else "FAIL"
            detail = f" ({violations})" if not passed else ""
            print(f"  {tag}  {chk['name']}{detail}")
            if not passed:
                failed.append(f"{chk['name']}: {violations}")
    conn.commit()
    return failed


@dag(
    dag_id="energy_quality_silver",
    description="Checks de calidad sobre silver.",
    schedule=None,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["warehouse", "medallion", "quality", "energy"],
)
def energy_quality_silver() -> None:
    """Ejecuta checks de calidad sobre silver."""

    @task()
    def ensure_quality_table() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE SCHEMA IF NOT EXISTS gold")
                cur.execute(QUALITY_DDL)

    @task()
    def check_silver() -> None:
        with _warehouse_connection() as conn:
            failed = _run_checks(SILVER_CHECKS, conn)
        if failed:
            raise ValueError("Silver checks failed: " + ", ".join(failed))

    tbl = ensure_quality_table()
    chk = check_silver()
    tbl.set_downstream(chk)


energy_quality_silver()
