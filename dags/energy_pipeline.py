"""DAG maestro: pipeline completo bronze a gold."""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.decorators import dag
from airflow.operators.trigger_dagrun import TriggerDagRunOperator

DEFAULT_ARGS = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}


@dag(
    dag_id="energy_pipeline",
    description="Pipeline: bronze > silver > quality > gold.",
    schedule="@monthly",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["warehouse", "medallion", "pipeline", "energy"],
)
def energy_pipeline() -> None:
    """Orquesta bronze, silver, quality y gold."""

    bronze = TriggerDagRunOperator(
        task_id="trigger_bronze",
        trigger_dag_id="energy_production_bronze",
        wait_for_completion=True,
        poke_interval=30,
        reset_dag_run=True,
        execution_timeout=timedelta(minutes=30),
    )

    silver = TriggerDagRunOperator(
        task_id="trigger_silver",
        trigger_dag_id="energy_silver",
        wait_for_completion=True,
        poke_interval=30,
        reset_dag_run=True,
        execution_timeout=timedelta(minutes=15),
    )

    quality_silver = TriggerDagRunOperator(
        task_id="trigger_quality_silver",
        trigger_dag_id="energy_quality_silver",
        wait_for_completion=True,
        poke_interval=30,
        reset_dag_run=True,
        execution_timeout=timedelta(minutes=10),
    )

    gold = TriggerDagRunOperator(
        task_id="trigger_gold",
        trigger_dag_id="energy_gold",
        wait_for_completion=True,
        poke_interval=30,
        reset_dag_run=True,
        execution_timeout=timedelta(minutes=15),
    )

    quality_gold = TriggerDagRunOperator(
        task_id="trigger_quality_gold",
        trigger_dag_id="energy_quality_gold",
        wait_for_completion=True,
        poke_interval=30,
        reset_dag_run=True,
        execution_timeout=timedelta(minutes=10),
    )

    bronze.set_downstream(silver)
    silver.set_downstream(quality_silver)
    quality_silver.set_downstream(gold)
    gold.set_downstream(quality_gold)


energy_pipeline()
