# Estrategia de carga Incremental Append por fecha lógica con idempotencia por partición

## Context and Problem Statement

La elección impacta en la idempotencia del procesamiento, la capacidad de reprocesamiento histórico y la complejidad de implementación.

## Decision Drivers

* El procesamiento DEBE ser idempotente: correr el mismo DAG dos veces para la misma fecha no debe duplicar ni corromper datos.
* DEBE ser posible reprocesar datos de una fecha arbitraria (backfill).
* El volumen actual es bajo (cientos de registros), no millones.
* La solución debe ser simple de implementar y verificar.

## Considered Options

* **Opción A (elegida):** Incremental append por `load_date` con idempotencia por particion (delete-and-insert por fecha).
* **Opción B:** Incremental append puro.
* **Opción C:** Full truncate-and-reload de toda la tabla en cada ejecucion.

## Decision Outcome

Opción elegida: A.

Cada ejecución del DAG opera sobre una única `load_date` (la fecha lógica de Airflow). El comportamiento es incremental a nivel tabla: cada nueva fecha agrega registros sin tocar las fechas anteriores, por lo que el histórico se acumula progresivamente. Para garantizar idempotencia dentro de cada fecha, se aplica un delete-and-insert por partición: antes de insertar, se eliminan los registros de esa `load_date` especifica y se reinsertan. Esto permite reejecutar el DAG para la misma fecha (backfill o retry) sin duplicar datos.

El patrón se aplica en las tres capas:
- **Bronze:** `DELETE FROM bronze.raw_wells WHERE load_date = %s` seguido de `INSERT`. Las demas fechas permanecen intactas, acumulando el histórico de fuentes crudas.
- **Silver:** idem para `silver.wells`, `silver.forecast` y `silver.data_quality_results`. Cada fecha tiene sus propios registros normalizados y checks de calidad.
- **Gold facts:** idem para `gold.fact_forecast`; cada fecha agrega su partición al histórico de hechos.
- **Gold dimensiones:** usan `ON CONFLICT ... DO UPDATE`, lo cual actualiza atributos si el pozo ya existe y lo inserta si es nuevo.

### Consequences

* **Bueno**, porque el histórico crece incrementalmente: suma una partición sin reescribir datos anteriores.
* **Bueno**, porque la idempotencia por partición es trivial: delete + insert para la misma fecha siempre produce el mismo estado sin afectar otras fechas.
* **Bueno**, porque el backfill se reduce a ejecutar el DAG con una fecha lógica distinta; no hay lógica condicional de "existe o no existe".
* **Malo**, porque dentro de cada fecha se reescribe todo aunque no haya cambios (no detecta deltas intra-particion).

### Confirmation

La decisión se verifica en los DAGs del pipeline:

* `dags/energy_production_bronze.py`: ingesta de datos crudos en bronze particionados por `load_date`. Los datos de otras fechas no se tocan.
* `dags/energy_silver.py`: promoción a silver con delete-and-insert limitado a la `load_date`.
* `dags/energy_gold.py`: `TRUNCATE` y recarga de dimensiones y hechos en gold (`gold.dim_pozo`, `gold.fact_produccion`).

## Pros and Cons of the Options

### Opción A - Incremental append con idempotencia por partición

* **Bueno**, porque acumula histórico sin reescribir datos anteriores.
* **Bueno**, porque la idempotencia es inherente al patrón delete-and-insert limitado a `load_date`.
* **Bueno**, porque el reprocesamiento de datos para una fecha pasada se puede hacer corriendo el DAG sólo para esa fecha (backfill).
* **Malo**, porque reescribe la partición completa de esa fecha aunque no hayan cambiado los datos.
* **Malo**, porque la ventana de delete insert no es atómica sin una transacción explicita (mitigado usando transacciones de psycopg2).

### Opción B - Incremental append puro (solo INSERT)

* **Bueno**, porque es el patrón más simple: solo inserta filas nuevas.
* **Bueno**, porque no borra nada, minimizando el riesgo de perder datos.
* **Malo**, porque rompe la idempotencia: reejecutar el DAG para la misma fecha duplica filas.
* **Malo**, porque un backfill o retry genera duplicados que requieren eliminar duplicaciones posteriormente.
* **Malo**, porque eliminar duplicaciones agrega complejidad y riesgo de inconsistencias.

### Opción C - Full truncate-and-reload

* **Bueno**, porque es el patrón más simple de entender.
* **Malo**, porque borra toda la historia en cada ejecución, impidiendo mantener datos de múltiples fechas.
* **Malo**, porque el backfill pierde sentido (al truncar se pierde lo anterior).
* **Malo**, porque no cumple con reprocesar una fecha específica sin afectar las demás.
* **Malo**, porque no es incremental (reescribe todo el contenido cada vez).