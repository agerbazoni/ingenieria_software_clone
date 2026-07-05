# Implementacion de las capas Medallion como schemas de PostgreSQL

## Context and Problem Statement

Se requiere utilizar arquitectura medallion (Bronze / Silver / Gold) para procesar los datos. La decisión pendiente es cómo implementarlas: dónde viven las tablas de cada capa, cómo se aíslan entre sí y cómo se integran con el resto del stack (Airflow, Grafana, OpenMetadata).

## Decision Drivers

* El stack tiene un PostgreSQL como data warehouse, desplegado en Docker Compose.
* Las tres capas deben estar aisladas lógicamente para que un usuario de BI solo consuma gold sin ver datos crudos de bronze.
* El DAG de Airflow debe poder escribir en las tres capas dentro de la misma transacción para garantizar consistencia.
* OpenMetadata debe poder catalogar y mostrar linaje tabla a tabla entre capas.
* Grafana debe conectarse a una única fuente de datos para consultar gold.

## Considered Options

* **Opción A (elegida):** Tres schemas (`bronze`, `silver`, `gold`) dentro de una única base de datos PostgreSQL (`warehouse`).
* **Opción B:** Tres bases de datos PostgreSQL separadas dentro de la misma instancia.

## Decision Outcome

Opción elegida: A. Las capas se crean en `infra/warehouse/init/01-create-schemas.sql` con `CREATE SCHEMA IF NOT EXISTS bronze / silver / gold`. Todas las tablas de cada capa viven bajo su pondschema corresiente (ej. `bronze.raw_wells`, `silver.wells`, `gold.fact_produccion`).

Esta implementación permite que el DAG abra una única conexión al warehouse y opere sobre las tres capas en la misma transacción. Las promociones bronze silver y silver gold son queries SQL entre schemas (`INSERT INTO silver.wells SELECT ... FROM bronze.raw_wells`), sin transferencia de datos entre procesos ni servicios.

### Consequences

* **Bueno**, porque una única conexión PostgreSQL basta para leer de una capa y escribir en la siguiente, simplificando el DAG y manteniendo consistencia transaccional.
* **Bueno**, porque el aislamiento por schema permite asignar permisos diferenciados: Grafana solo necesita `USAGE` y `SELECT` en `gold`.
* **Bueno**, porque OpenMetadata cataloga los tres schemas como entidades separadas dentro del mismo servicio de base de datos, lo que hace el linaje tabla a tabla navegable sin configuracion extra.
* **Bueno**, porque no agrega infraestructura: el mismo contenedor PostgreSQL que ya existia aloja las tres capas.
* **Malo**, porque las tres capas comparten recursos de computo (CPU, memoria, I/O) de una unica instancia PostgreSQL.
* **Malo**, porque PostgreSQL no permite hacer queries cross database facilmente.

### Confirmation

La decisión se verifica en:

* `infra/warehouse/init/01-create-schemas.sql`: crea schemas `bronze`, `silver`, `gold` dentro de la base `warehouse`.
* `dags/energy_production_bronze.py`, `dags/energy_silver.py`, `dags/energy_gold.py`: todas las tareas usan `_warehouse_connection()` y referencian tablas con prefijo de schema (`bronze.produccion`, `silver.produccion`, `gold.dim_pozo`, `gold.fact_produccion`).
* `infra/docker-compose.yml`: un único servicio `warehouse` sin bases de datos adicionales.
* `infra/openmetadata/ingest_warehouse.py`: registra los tres schemas y sus tablas bajo un solo servicio de base de datos en OpenMetadata.

## Pros and Cons of the Options

### Opción A - Tres schemas en una unica base de datos

* **Bueno**, porque las transacciones pueden abarcar las tres capas: si falla silver, bronze no queda en estado inconsistente.
* **Bueno**, porque el backup y restore es una unica operacion.
* **Bueno**, porque el deploy se reduce a un `CREATE SCHEMA` en el init script sin contenedores ni servicios adicionales.
* **Malo**, porque no hay aislamiento de recursos entre capas.
* **Malo**, porque los logs de PostgreSQL mezclan actividad de las tres capas.

### Opción B - Tres bases de datos PostgreSQL separadas

* **Bueno**, porque cada capa tiene su propio espacio de nombres completo sin riesgo de colision.
* **Bueno**, porque se puede hacer backup y restore independiente por capa.
* **Malo**, porque PostgreSQL no soporta queries cross database directas, lo que agrega complejidad y latencia.
* **Malo**, porque Airflow necesitaria tres conexiones distintas en lugar de una, complicando la configuracion y perdiendo la consistencia transaccional entre capas.
* **Malo**, porque OpenMetadata y Grafana necesitarian tres datasources separados en lugar de uno.