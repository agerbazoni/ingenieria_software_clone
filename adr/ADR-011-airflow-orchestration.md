# Uso de Apache Airflow como orquestador de workflows de datos

## Context and Problem Statement

Se requiere una herramienta de orquestación con DAGs definidos como código, retries con backoff, logs y estados accesibles. El stack actual ya corre en Docker Compose sobre EC2 y el warehouse PostgreSQL expone los schemas `bronze`, `silver` y `gold`.

## Decision Drivers

* Debe cumplir el requerimiento de DAGs como codigo.
* Debe soportar retries con backoff y observabilidad minima por tarea.
* Debe permitir backfill por rango de fechas.
* Debe poder ejecutarse en EC2 con Docker Compose.
* Debe integrarse con el warehouse PostgreSQL sin guardar credenciales en el repositorio.

## Considered Options

* **Opcion A (elegida):** Apache Airflow 2.9.1 con webserver, scheduler y metadata DB propia.
* **Opcion B:** Prefect.
* **Opcion C:** Dagster.

## Decision Outcome

Opcion: A. En este repositorio se despliega con la imagen `apache/airflow:2.9.1-python3.11`, usando `LocalExecutor` para mantener una arquitectura simple en una unica EC2 con Docker Compose. El tipo de carga elegido para esta primera versión es full refresh por `load_date`, implementado como delete-and-insert/upsert por fecha lógica. Esta decisión reduce complejidad y permite reprocesar históricos de manera verificable sin duplicar datos para la misma fecha de carga.

### Consequences

* **Bueno**, porque Airflow cubre DAGs como código, retries con backoff, logs, estados y backfill.
* **Bueno**, porque el equipo puede mostrar la UI y los logs de ejecucion como evidencia operativa.
* **Bueno**, porque Docker Compose permite desplegar webserver, scheduler y metadata DB junto al stack actual.
* **Bueno**, porque el DAG descarga datos públicos por HTTP (datos.energia.gob.ar) y escribe en el warehouse PostgreSQL mediante variables de entorno.
* **Malo**, porque Airflow agrega servicios y consumo de recursos a la EC2.
* **Malo**, porque la imagen oficial con `_PIP_ADDITIONAL_REQUIREMENTS` tarda más en iniciar.

### Confirmation

La decisión se verifica en:
* `infra/docker-compose.yml`: servicios `airflow-postgres`, `airflow-init`, `airflow-webserver` y `airflow-scheduler`.
* `dags/energy_production_bronze.py`, `dags/energy_silver.py`, `dags/energy_gold.py`: DAGs versionados con retries, backoff exponencial y carga medallion (bronze, silver, gold) que alimentan la capa gold consumida por la API.

## Pros and Cons of the Options

### Opcion A - Apache Airflow

* **Bueno**, porque el concepto de DAG y tarea coincide con lo pedido.
* **Bueno**, porque soporta backfill por CLI y UI, y expone logs por tarea.
* **Malo**, porque requiere webserver, scheduler y base de metadata.
* **Malo**, porque es mas pesado que otras opciones para una única EC2.

### Opcion B - Prefect

* **Bueno**, porque es mas liviano y tiene una experiencia de desarrollo simple.
* **Bueno**, porque puede modelar flows en Python con menos infraestructura.
* **Malo**, porque el requerimiento habla explícitamente de DAGs y Airflow lo representa de forma más directa.

### Opcion C - Dagster

* **Bueno**, porque su modelo de assets encaja bien con arquitectura medallion.
* **Bueno**, porque ofrece una UI moderna y buena experiencia para data assets.
* **Malo**, porque el equipo ya cuenta con ejemplos de Airflow para guiar la implementacion.