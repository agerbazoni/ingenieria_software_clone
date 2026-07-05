"""DAG de extracción Bronze: descarga CSVs desde datos.gob.ar."""

from __future__ import annotations

import io
import os
from datetime import datetime, timedelta
from typing import Any

from airflow.decorators import dag, task
from airflow.operators.python import get_current_context

SOURCES: dict[str, dict[str, str]] = {
    "produccion_no_convencional": {
        "url": (
            "http://datos.energia.gob.ar/dataset/"
            "c846e79c-026c-4040-897f-1ad3543b407c/resource/"
            "b5b58cdc-9e07-41f9-b392-fb9ec68b0725/download/"
            "produccin-de-pozos-de-gas-y-petrleo-no-convencional.csv"
        ),
        "table": "raw_produccion_no_convencional",
    },
    "listado_pozos": {
        "url": (
            "http://datos.energia.gob.ar/dataset/"
            "c846e79c-026c-4040-897f-1ad3543b407c/resource/"
            "cbfa4d79-ffb3-4096-bab5-eb0dde9a8385/download/"
            "listado-de-pozos-cargados-por-empresas-operadoras.csv"
        ),
        "table": "raw_listado_pozos",
    },
}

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


def _load_date_from_context() -> str:
    context = get_current_context()
    return str(context["logical_date"].date().isoformat())


@dag(
    dag_id="energy_production_bronze",
    description="Descarga CSVs de energía a bronze.",
    schedule=None,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["warehouse", "medallion", "bronze", "energy"],
)
def energy_production_bronze() -> None:
    """Descarga CSVs de producción y pozos a bronze."""

    @task()
    def ensure_bronze_tables() -> None:
        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                for source in SOURCES.values():
                    table = source["table"]
                    cur.execute(
                        f"""
                        CREATE TABLE IF NOT EXISTS
                        bronze.{table} (
                            _load_date date NOT NULL,
                            _loaded_at timestamptz
                                NOT NULL DEFAULT now(),
                            _source_url text NOT NULL
                        )
                    """
                    )

    @task()
    def extract_source(source_key: str) -> dict[str, Any]:
        import pandas as pd

        load_date = _load_date_from_context()
        source = SOURCES[source_key]
        url = source["url"]
        table = source["table"]
        chunk_size = 50_000
        total_rows = 0
        cols_ready = False

        print(f"Descargando {source_key} desde {url}")

        with _warehouse_connection() as conn:
            with conn.cursor() as cur:
                reader = pd.read_csv(url, dtype=str, chunksize=chunk_size)
                for chunk in reader:
                    chunk["_load_date"] = load_date
                    chunk["_source_url"] = url

                    if not cols_ready:
                        columns = list(chunk.columns)
                        existing = _get_existing_cols(cur, table)
                        for col in columns:
                            if col not in existing:
                                cur.execute(
                                    f"ALTER TABLE bronze.{table}"
                                    f' ADD COLUMN "{col}" text'
                                )
                        conn.commit()
                        cols_ready = True

                    col_list = ", ".join(columns)
                    buf = io.StringIO()
                    chunk.to_csv(buf, index=False, header=False)
                    buf.seek(0)
                    cur.copy_expert(
                        f"COPY bronze.{table} ({col_list})" " FROM STDIN WITH CSV",
                        buf,
                    )
                    conn.commit()
                    total_rows += len(chunk)
                    print(f"  chunk: {len(chunk)} filas")

        print(f"Bronze cargado: bronze.{table}" f" ({total_rows} filas)")
        return {
            "source_key": source_key,
            "table": f"bronze.{table}",
            "rows": total_rows,
            "load_date": load_date,
        }

    tables_ready = ensure_bronze_tables()

    for key in SOURCES:
        extraction = extract_source(key)
        tables_ready.set_downstream(extraction)


def _get_existing_cols(cursor: Any, table: str) -> set[str]:
    cursor.execute(
        "SELECT column_name"
        " FROM information_schema.columns"
        " WHERE table_schema = 'bronze'"
        " AND table_name = %s",
        (table,),
    )
    return {row[0] for row in cursor.fetchall()}


energy_production_bronze()
