# Chequeos de calidad de datos persistidos con consecuencia operativa

## Context and Problem Statement

La adenda requiere chequeos de calidad que cubran al menos 3 dimensiones, cuyos resultados queden persistidos. Además, un check fallido DEBE tener consecuencia operativa (alerta, bloqueo de promoción aguas abajo o marca de calidad visible).

## Decision Drivers

* Los resultados de calidad DEBEN persistirse en el warehouse, no solo loguearse.
* Un fallo DEBE bloquear la promoción de datos a capas superiores.
* Se requieren al menos 3 dimensiones de calidad distintas.
* La implementación debe integrarse con el DAG de Airflow existente sin agregar herramientas externas pesadas.
* Los resultados deben ser consultables desde Grafana y OpenMetadata.

## Considered Options

* **Opción A (elegida):** Checks implementados en Python dentro del DAG de Airflow, persistidos en `gold.data_quality_results`, con bloqueo de promoción si fallan.
* **Opción B:** Great Expectations como framework externo de calidad.

## Decision Outcome

Opción elegida: A. Los chequeos se ejecutan una vez que los datos fueron promovidos a cada capa. `dags/energy_quality_silver.py` valida las tablas silver ya cargadas, y `dags/energy_quality_gold.py` valida las tablas gold. Los checks cubren 4 dimensiones de calidad:

**Checks sobre Silver** (`energy_quality_silver.py`):

| Check | Dimension | Valida |
|-------|-----------|--------|
| `silver_produccion_required_cols` | **Schema** | Que `silver.produccion` tenga las columnas esperadas (idpozo, anio, mes, periodo, prod_pet, etc.) |
| `silver_pozos_required_cols` | **Schema** | Que `silver.pozos` tenga las columnas esperadas (idpozo, sigla, cuenca, provincia, etc.) |
| `silver_produccion_pk_not_null` | **Completeness** | Que idpozo, anio y mes no sean null en produccion |
| `silver_pozos_pk_not_null` | **Completeness** | Que idpozo no sea null en pozos |
| `silver_produccion_mes_range` | **Validity** | Que mes este entre 1 y 12 |
| `silver_produccion_anio_range` | **Validity** | Que anio este entre 2000 y 2030 |
| `silver_produccion_no_large_negative` | **Validity** | Que prod_pet, prod_gas y prod_agua no tengan valores negativos grandes (< -100) |

**Checks sobre Gold** (`energy_quality_gold.py`):

| Check | Dimension | Valida |
|-------|-----------|--------|
| `gold_fact_required_cols` | **Schema** | Que `gold.fact_produccion` tenga las columnas esperadas (pozo_sk, empresa_sk, periodo, prod_pet, etc.) |
| `gold_dim_pozo_required_cols` | **Schema** | Que `gold.dim_pozo` tenga las columnas esperadas (pozo_sk, idpozo, sigla, etc.) |
| `gold_fact_periodo_not_null` | **Completeness** | Que periodo no sea null en fact_produccion |
| `gold_fact_pozo_matched` | **Completeness** | Que pozo_sk no sea null (todo registro tiene un pozo asociado) |
| `gold_fact_count_matches_silver` | **Consistency** | Que la cantidad de registros en gold coincida con silver |
| `gold_fact_periodos_in_dim` | **Consistency** | Que cada periodo en fact_produccion exista en dim_tiempo |
| `gold_fact_empresas_in_dim` | **Consistency** | Que cada empresa_sk en fact_produccion exista en dim_empresa |

Los resultados se persisten en `gold.data_quality_results` con las columnas: `check_id`, `check_ts`, `dimension`, `check_name`, `target_table`, `passed` (boolean), `rows_failed`.

**Consecuencia operativa:** si cualquier check falla, la tarea lanza un `ValueError` que detiene el DAG. Airflow reintenta la tarea y si persiste el fallo queda visible en la UI de Airflow como tarea fallida.

### Consequences

* **Bueno**, porque los resultados quedan en una tabla SQL consultable desde Grafana, Airflow y OpenMetadata.
* **Bueno**, porque el bloqueo de promoción es una consecuencia operativa real.
* **Bueno**, porque no agrega dependencias externas al stack.
* **Malo**, porque los checks están acoplados al código Python del DAG, cambiar un check requiere modificar el DAG y hacer redeploy.
* **Malo**, porque no tiene UI propia de data quality (se consulta via SQL o Grafana).

### Confirmation

La decisión se verifica en:

* `dags/energy_quality_silver.py`: ejecuta checks de calidad sobre silver (schema, completeness, validity) y persiste resultados en `gold.data_quality_results`.
* `dags/energy_quality_gold.py`: ejecuta checks de calidad sobre gold (schema, completeness, consistency) y persiste resultados en `gold.data_quality_results`.
* `dags/energy_silver.py`: promoción bronze a silver que depende de los checks de calidad, si fallan, se bloquea la promoción.
* `infra/grafana/dashboards/pipeline-admin.json`: dashboard que visualiza los resultados de calidad.

## Pros and Cons of the Options

### Opción A - Checks en Python dentro del DAG

* **Bueno**, porque se ejecutan como parte natural del pipeline sin orquestar otro proceso.
* **Bueno**, porque el bloqueo de promoción es inmediato.
* **Bueno**, porque no requiere instalar ni configurar herramientas adicionales.
* **Malo**, porque carece de un catálogo visual de checks.
* **Malo**, porque agregar nuevos checks requiere modificar código Python.

### Opción B - Great Expectations

* **Bueno**, porque es el framework de referencia para data quality con UI propia (Data Docs), versionado de expectativas y suites reutilizables.
* **Bueno**, porque tiene integracion nativa con Airflow via operadores.
* **Malo**, porque agrega una dependencia significativa al stack.
* **Malo**, porque los resultados por defecto se generan como HTML estatico.