"""Airflow DAG for the wells medallion warehouse pipeline."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from airflow.decorators import dag, task
from airflow.operators.python import get_current_context

PROJECT_DATA_DIR = Path(os.getenv("PROJECT_DATA_DIR", "/opt/airflow/project_data"))

DEFAULT_ARGS = {
    "owner": "data-engineering",
    "retries": 3,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=15),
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


def _read_source_json(file_name: str, key_env: str) -> Any:
    bucket = os.getenv("SOURCE_S3_BUCKET", "").strip()
    source_key = os.getenv(key_env, file_name).strip() or file_name

    if bucket:
        import boto3

        response = boto3.client(
            "s3",
            region_name=os.getenv("AWS_REGION", "us-east-2"),
        ).get_object(Bucket=bucket, Key=source_key)
        return json.loads(response["Body"].read().decode("utf-8"))

    with (PROJECT_DATA_DIR / file_name).open(encoding="utf-8") as source_file:
        return json.load(source_file)


def _source_name(file_name: str, key_env: str) -> str:
    bucket = os.getenv("SOURCE_S3_BUCKET", "").strip()
    source_key = os.getenv(key_env, file_name).strip() or file_name
    if bucket:
        return f"s3://{bucket}/{source_key}"
    return str(PROJECT_DATA_DIR / file_name)


def _load_date_from_context() -> str:
    context = get_current_context()
    logical_date = context["logical_date"]
    return str(logical_date.date().isoformat())


def _run_id_from_context() -> str:
    return str(get_current_context()["run_id"])


def _forecast_row_count(forecast_payload: dict[str, Any]) -> int:
    return sum(len(entries) for entries in forecast_payload.values())


def _quality_result(
    run_id: str,
    load_date: str,
    check_name: str,
    dimension: str,
    status: str,
    observed_value: str,
    threshold: str,
    details: dict[str, Any],
) -> tuple[str, str, str, str, str, str, str, str, dict[str, Any]]:
    return (
        "medallion_wells_pipeline",
        run_id,
        load_date,
        check_name,
        dimension,
        status,
        observed_value,
        threshold,
        details,
    )


def _build_quality_results(
    run_id: str,
    load_date: str,
    wells_payload: list[dict[str, Any]],
    forecast_payload: dict[str, list[dict[str, Any]]],
) -> list[tuple[str, str, str, str, str, str, str, str, dict[str, Any]]]:
    required_well_fields = {"id_well", "available_from"}
    required_forecast_fields = {"date", "prod"}

    invalid_wells = [
        row for row in wells_payload if not required_well_fields.issubset(row)
    ]
    invalid_forecast = [
        {"id_well": id_well, "entry": entry}
        for id_well, entries in forecast_payload.items()
        for entry in entries
        if not required_forecast_fields.issubset(entry)
    ]
    wells_with_missing_values = [
        row
        for row in wells_payload
        if not row.get("id_well") or not row.get("available_from")
    ]
    forecast_with_missing_values = [
        {"id_well": id_well, "entry": entry}
        for id_well, entries in forecast_payload.items()
        for entry in entries
        if not id_well or not entry.get("date") or entry.get("prod") is None
    ]
    known_wells = {row.get("id_well") for row in wells_payload}
    forecast_without_well = [
        id_well for id_well in forecast_payload if id_well not in known_wells
    ]

    checks: list[tuple[str, str, list[Any], str]] = [
        (
            "required_fields_wells",
            "schema",
            invalid_wells,
            "0 invalid records",
        ),
        (
            "required_fields_forecast",
            "schema",
            invalid_forecast,
            "0 invalid records",
        ),
        (
            "not_null_wells",
            "completeness",
            wells_with_missing_values,
            "0 null business keys or dates",
        ),
        (
            "not_null_forecast",
            "completeness",
            forecast_with_missing_values,
            "0 null production records",
        ),
        (
            "forecast_well_fk",
            "referential_integrity",
            forecast_without_well,
            "0 orphan forecast well ids",
        ),
    ]

    return [
        _quality_result(
            run_id=run_id,
            load_date=load_date,
            check_name=check_name,
            dimension=dimension,
            status="pass" if not failures else "fail",
            observed_value=str(len(failures)),
            threshold=threshold,
            details={"failures": failures[:20]},
        )
        for check_name, dimension, failures, threshold in checks
    ]


def _insert_lineage_event(
    cursor: Any,
    run_id: str,
    load_date: str,
    source_table: str,
    target_table: str,
    details: dict[str, Any],
) -> None:
    from psycopg2.extras import Json

    cursor.execute(
        """
        INSERT INTO silver.lineage_events (
            dag_id, run_id, source_table, target_table, load_date, event_type, details
        )
        VALUES (
            'medallion_wells_pipeline', %s, %s, %s, %s, 'promote', %s
        )
        """,
        (run_id, source_table, target_table, load_date, Json(details)),
    )


@dag(
    dag_id="medallion_wells_pipeline",
    description="Carga fuentes de pozos al warehouse con arquitectura medallion.",
    schedule="@daily",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["warehouse", "medallion", "airflow"],
)
def medallion_wells_pipeline() -> None:
    """Build bronze, silver and gold layers for wells and forecast data."""

    @task()
    def ensure_warehouse_objects() -> None:
        ddl = """
        CREATE TABLE IF NOT EXISTS bronze.raw_wells (
            load_date date NOT NULL,
            source_name text NOT NULL,
            payload jsonb NOT NULL,
            loaded_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (load_date, source_name)
        );

        CREATE TABLE IF NOT EXISTS bronze.raw_forecast (
            load_date date NOT NULL,
            source_name text NOT NULL,
            payload jsonb NOT NULL,
            loaded_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (load_date, source_name)
        );

        CREATE TABLE IF NOT EXISTS silver.wells (
            load_date date NOT NULL,
            id_well text NOT NULL,
            available_from date NOT NULL,
            loaded_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (load_date, id_well)
        );

        CREATE TABLE IF NOT EXISTS silver.forecast (
            load_date date NOT NULL,
            id_well text NOT NULL,
            forecast_date date NOT NULL,
            prod numeric(18, 4) NOT NULL,
            loaded_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (load_date, id_well, forecast_date)
        );

        CREATE TABLE IF NOT EXISTS silver.data_quality_results (
            dag_id text NOT NULL,
            run_id text NOT NULL,
            load_date date NOT NULL,
            check_name text NOT NULL,
            dimension text NOT NULL,
            status text NOT NULL CHECK (status IN ('pass', 'fail')),
            observed_value text NOT NULL,
            threshold text NOT NULL,
            details jsonb NOT NULL DEFAULT '{}'::jsonb,
            checked_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (dag_id, load_date, check_name)
        );

        CREATE TABLE IF NOT EXISTS silver.lineage_events (
            lineage_event_id bigserial PRIMARY KEY,
            dag_id text NOT NULL,
            run_id text NOT NULL,
            source_table text NOT NULL,
            target_table text NOT NULL,
            load_date date NOT NULL,
            event_type text NOT NULL,
            details jsonb NOT NULL DEFAULT '{}'::jsonb,
            created_at timestamptz NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS gold.dim_well (
            well_key integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            id_well text NOT NULL UNIQUE,
            available_from date NOT NULL,
            updated_at timestamptz NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS gold.dim_date (
            date_key integer PRIMARY KEY,
            full_date date NOT NULL UNIQUE,
            year integer NOT NULL,
            month integer NOT NULL,
            day integer NOT NULL
        );

        CREATE TABLE IF NOT EXISTS gold.fact_forecast (
            well_key integer NOT NULL REFERENCES gold.dim_well(well_key),
            date_key integer NOT NULL REFERENCES gold.dim_date(date_key),
            load_date date NOT NULL,
            production numeric(18, 4) NOT NULL,
            loaded_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (well_key, date_key, load_date)
        );
        """
        with _warehouse_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(ddl)

    @task()
    def extract_to_bronze() -> dict[str, Any]:
        from psycopg2.extras import Json

        load_date = _load_date_from_context()
        run_id = _run_id_from_context()
        wells_payload = _read_source_json("wells.json", "WELLS_SOURCE_KEY")
        forecast_payload = _read_source_json("forecast.json", "FORECAST_SOURCE_KEY")

        if not isinstance(wells_payload, list):
            raise ValueError("wells source must contain a JSON array")
        if not isinstance(forecast_payload, dict):
            raise ValueError("forecast source must contain a JSON object")

        with _warehouse_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM bronze.raw_wells WHERE load_date = %s", (load_date,)
                )
                cursor.execute(
                    "DELETE FROM bronze.raw_forecast WHERE load_date = %s",
                    (load_date,),
                )
                cursor.execute(
                    """
                    INSERT INTO bronze.raw_wells (load_date, source_name, payload)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        load_date,
                        _source_name("wells.json", "WELLS_SOURCE_KEY"),
                        Json(wells_payload),
                    ),
                )
                cursor.execute(
                    """
                    INSERT INTO bronze.raw_forecast (load_date, source_name, payload)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        load_date,
                        _source_name("forecast.json", "FORECAST_SOURCE_KEY"),
                        Json(forecast_payload),
                    ),
                )

        print(
            "Bronze load complete: "
            f"{len(wells_payload)} wells, "
            f"{_forecast_row_count(forecast_payload)} forecast rows"
        )
        return {"load_date": load_date, "run_id": run_id}

    @task()
    def promote_bronze_to_silver(info: dict[str, Any]) -> dict[str, Any]:
        from psycopg2.extras import Json, execute_values

        load_date = str(info["load_date"])
        run_id = str(info["run_id"])

        with _warehouse_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT payload FROM bronze.raw_wells WHERE load_date = %s",
                    (load_date,),
                )
                wells_payload = cursor.fetchone()[0]
                cursor.execute(
                    "SELECT payload FROM bronze.raw_forecast WHERE load_date = %s",
                    (load_date,),
                )
                forecast_payload = cursor.fetchone()[0]

                quality_results = _build_quality_results(
                    run_id=run_id,
                    load_date=load_date,
                    wells_payload=wells_payload,
                    forecast_payload=forecast_payload,
                )
                cursor.execute(
                    """
                    DELETE FROM silver.data_quality_results
                    WHERE dag_id = 'medallion_wells_pipeline' AND load_date = %s
                    """,
                    (load_date,),
                )
                execute_values(
                    cursor,
                    """
                    INSERT INTO silver.data_quality_results (
                        dag_id, run_id, load_date, check_name, dimension, status,
                        observed_value, threshold, details
                    )
                    VALUES %s
                    """,
                    [(*result[:-1], Json(result[-1])) for result in quality_results],
                )

                failed_checks = [
                    result[3] for result in quality_results if result[5] == "fail"
                ]
                connection.commit()
                if failed_checks:
                    raise ValueError(f"Data quality checks failed: {failed_checks}")

                cursor.execute(
                    "DELETE FROM silver.wells WHERE load_date = %s", (load_date,)
                )
                cursor.execute(
                    "DELETE FROM silver.forecast WHERE load_date = %s",
                    (load_date,),
                )
                execute_values(
                    cursor,
                    """
                    INSERT INTO silver.wells (load_date, id_well, available_from)
                    VALUES %s
                    """,
                    [
                        (load_date, row["id_well"], row["available_from"])
                        for row in wells_payload
                    ],
                )
                execute_values(
                    cursor,
                    """
                    INSERT INTO silver.forecast (
                        load_date, id_well, forecast_date, prod
                    )
                    VALUES %s
                    """,
                    [
                        (load_date, id_well, entry["date"], entry["prod"])
                        for id_well, entries in forecast_payload.items()
                        for entry in entries
                    ],
                )
                _insert_lineage_event(
                    cursor,
                    run_id,
                    load_date,
                    "bronze.raw_wells",
                    "silver.wells",
                    {"rows": len(wells_payload)},
                )
                _insert_lineage_event(
                    cursor,
                    run_id,
                    load_date,
                    "bronze.raw_forecast",
                    "silver.forecast",
                    {"rows": _forecast_row_count(forecast_payload)},
                )

        print("Silver promotion complete")
        return {"load_date": load_date, "run_id": run_id}

    @task()
    def promote_silver_to_gold(info: dict[str, Any]) -> dict[str, Any]:
        load_date = str(info["load_date"])
        run_id = str(info["run_id"])

        with _warehouse_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO gold.dim_well (id_well, available_from)
                    SELECT id_well, available_from
                    FROM silver.wells
                    WHERE load_date = %s
                    ON CONFLICT (id_well) DO UPDATE SET
                        available_from = EXCLUDED.available_from,
                        updated_at = now()
                    """,
                    (load_date,),
                )
                cursor.execute(
                    """
                    INSERT INTO gold.dim_date (date_key, full_date, year, month, day)
                    SELECT DISTINCT
                        to_char(forecast_date, 'YYYYMMDD')::integer,
                        forecast_date,
                        extract(year from forecast_date)::integer,
                        extract(month from forecast_date)::integer,
                        extract(day from forecast_date)::integer
                    FROM silver.forecast
                    WHERE load_date = %s
                    ON CONFLICT (date_key) DO NOTHING
                    """,
                    (load_date,),
                )
                cursor.execute(
                    "DELETE FROM gold.fact_forecast WHERE load_date = %s",
                    (load_date,),
                )
                cursor.execute(
                    """
                    INSERT INTO gold.fact_forecast (
                        well_key, date_key, load_date, production
                    )
                    SELECT
                        dw.well_key,
                        dd.date_key,
                        sf.load_date,
                        sf.prod
                    FROM silver.forecast sf
                    JOIN gold.dim_well dw ON dw.id_well = sf.id_well
                    JOIN gold.dim_date dd ON dd.full_date = sf.forecast_date
                    WHERE sf.load_date = %s
                    """,
                    (load_date,),
                )
                cursor.execute(
                    "SELECT count(*) FROM gold.fact_forecast WHERE load_date = %s",
                    (load_date,),
                )
                fact_rows = int(cursor.fetchone()[0])
                _insert_lineage_event(
                    cursor,
                    run_id,
                    load_date,
                    "silver.forecast",
                    "gold.fact_forecast",
                    {"rows": fact_rows},
                )

        print(f"Gold promotion complete: {fact_rows} fact rows")
        return {"load_date": load_date, "fact_rows": fact_rows}

    @task()
    def validate_gold(info: dict[str, Any]) -> None:
        fact_rows = int(info["fact_rows"])
        if fact_rows <= 0:
            raise ValueError("Gold fact table has no rows for this load date")
        print(f"Gold validation passed for {info['load_date']}: {fact_rows} rows")

    objects_ready = ensure_warehouse_objects()
    bronze_info = extract_to_bronze()
    objects_ready.set_downstream(bronze_info)
    silver_info = promote_bronze_to_silver(bronze_info)
    gold_info = promote_silver_to_gold(silver_info)
    validate_gold(gold_info)


medallion_wells_pipeline()
