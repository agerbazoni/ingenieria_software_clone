"""DAG de calidad de datos: checks sobre Gold."""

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

GOLD_CHECKS: list[dict[str, str]] = [
    {
        "dimension": "schema",
        "name": "gold_fact_required_cols",
        "table": "gold.fact_produccion",
        "sql": """
SELECT COUNT(*) FROM (
    VALUES ('pozo_sk'),('empresa_sk'),('periodo'),
           ('prod_pet'),('prod_gas'),('prod_agua')
) AS expected(col)
WHERE col NOT IN (
    SELECT column_name
    FROM information_schema.columns
    WHERE table_schema = 'gold'
      AND table_name = 'fact_produccion'
)""",
    },
    {
        "dimension": "schema",
        "name": "gold_dim_pozo_required_cols",
        "table": "gold.dim_pozo",
        "sql": """
SELECT COUNT(*) FROM (
    VALUES ('pozo_sk'),('idpozo'),('sigla'),
           ('coordenadax'),('coordenaday')
) AS expected(col)
WHERE col NOT IN (
    SELECT column_name
    FROM information_schema.columns
    WHERE table_schema = 'gold'
      AND table_name = 'dim_pozo'
)""",
    },
    {
        "dimension": "completeness",
        "name": "gold_fact_periodo_not_null",
        "table": "gold.fact_produccion",
        "sql": """
SELECT COUNT(*) FROM gold.fact_produccion
WHERE periodo IS NULL""",
    },
    {
        "dimension": "completeness",
        "name": "gold_fact_pozo_matched",
        "table": "gold.fact_produccion",
        "sql": """
SELECT COUNT(*) FROM gold.fact_produccion
WHERE pozo_sk IS NULL""",
    },
    {
        "dimension": "consistency",
        "name": "gold_fact_count_matches_silver",
        "table": "gold.fact_produccion",
        "sql": """
SELECT ABS(
    (SELECT COUNT(*) FROM gold.fact_produccion) -
    (SELECT COUNT(*) FROM silver.produccion)
)""",
    },
    {
        "dimension": "consistency",
        "name": "gold_fact_periodos_in_dim",
        "table": "gold.fact_produccion",
        "sql": """
SELECT COUNT(*) FROM (
    SELECT DISTINCT periodo
    FROM gold.fact_produccion
    EXCEPT
    SELECT periodo FROM gold.dim_tiempo
) AS missing""",
    },
    {
        "dimension": "consistency",
        "name": "gold_fact_empresas_in_dim",
        "table": "gold.fact_produccion",
        "sql": """
SELECT COUNT(*) FROM (
    SELECT DISTINCT empresa_sk
    FROM gold.fact_produccion
    WHERE empresa_sk IS NOT NULL
    EXCEPT
    SELECT empresa_sk FROM gold.dim_empresa
) AS missing""",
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
    dag_id="energy_quality_gold",
    description="Checks de calidad sobre gold.",
    schedule=None,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["warehouse", "medallion", "quality", "energy"],
)
def energy_quality_gold() -> None:
    """Ejecuta checks de calidad sobre gold."""

    @task()
    def ensure_quality_table() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE SCHEMA IF NOT EXISTS gold")
                cur.execute(QUALITY_DDL)

    @task()
    def check_gold() -> None:
        with _warehouse_connection() as conn:
            failed = _run_checks(GOLD_CHECKS, conn)
        if failed:
            raise ValueError("Gold checks failed: " + ", ".join(failed))

    tbl = ensure_quality_table()
    chk = check_gold()
    tbl.set_downstream(chk)


energy_quality_gold()
