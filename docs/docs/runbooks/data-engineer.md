# Runbook: Reprocesamiento histórico (Backfill) del pipeline medallion

## Propósito y disparador

Este procedimiento reprocesa los datos del pipeline para una o varias fechas historicas. Se ejecuta cuando:

- Un check de calidad fallo y, tras corregir la fuente, se necesita regenerar las capas silver y gold para esa fecha.
- Se incorpora una nueva fuente de datos y se quiere cargar el historico.

## Rol y prerrequisitos

**Rol:** Data Engineer

**Prerrequisitos:**

- Acceso SSH a la instancia EC2 o acceso a la UI de Airflow (`http://3.132.147.252:8080`, credenciales admin/admin).
- Permisos para ejecutar `docker compose exec` en la EC2 (usuario con acceso al grupo `docker`).
- Acceso de lectura al repositorio Git para verificar la versión del DAG desplegado.

## Pasos

1. **Verificar el estado actual del pipeline:**
   ```bash
   # Conectar a la EC2
   ssh -i <key.pem> ec2-user@3.132.147.252
   cd /home/ec2-user/app/infra

   # Verificar que los servicios estan corriendo
   docker compose ps
   # Deben aparecer: airflow-webserver, airflow-scheduler, warehouse (healthy)
   ```

2. **Identificar la fecha o rango a reprocesar:**
   ```bash
   # Ver las ejecuciones recientes del DAG y su estado
   docker compose exec airflow-webserver airflow dags list-runs -d energy_production_bronze --limit 10
   ```

3. **Verificar los checks de calidad de esa fecha (si el disparador fue un fallo):**
   ```bash
   docker compose exec warehouse psql -U warehouse -d warehouse -c \
     "SELECT check_name, dimension, status, observed_value
      FROM gold.data_quality_results
      WHERE load_date = '2024-06-15'
      ORDER BY check_name;"
   ```

4. **Ejecutar el backfill para la fecha deseada:**
   ```bash
   # Backfill de una fecha especifica (ejecutar para cada DAG en orden)
   for dag in energy_production_bronze energy_silver energy_gold; do
     docker compose exec airflow-webserver \
       airflow dags backfill $dag \
         --start-date 2024-06-15 \
         --end-date 2024-06-15 \
         --reset-dagruns
   done
   ```

   Para un rango de fechas:
   ```bash
   for dag in energy_production_bronze energy_silver energy_gold; do
     docker compose exec airflow-webserver \
       airflow dags backfill $dag \
         --start-date 2024-06-01 \
         --end-date 2024-06-30 \
         --reset-dagruns
   done
   ```

   El flag `--reset-dagruns` permite re-ejecutar fechas que ya tienen un DAG
   run exitoso.

5. **Monitorear la ejecucion:**
   - Abrir la UI de Airflow (`http://3.132.147.252:8080`).
   - Navegar a DAGs > `energy_production_bronze` (o el DAG correspondiente) > Grid view.
   - Verificar que cada tarea pasa a estado `success` (verde).
   - Si una tarea falla, hacer click en ella para ver los logs.

6. **Verificar los datos reprocesados en el warehouse:**
   ```bash
   # Verificar bronze
   docker compose exec warehouse psql -U warehouse -d warehouse -c \
     "SELECT load_date, source_name, loaded_at
      FROM bronze.raw_wells
      WHERE load_date = '2024-06-15';"

   # Verificar gold
   docker compose exec warehouse psql -U warehouse -d warehouse -c \
     "SELECT count(*), min(production), max(production)
      FROM gold.fact_produccion
      WHERE load_date = '2024-06-15';"
   ```

## Validación

El reprocesamiento fue exitoso si:

- El DAG run aparece en estado `success` en la UI de Airflow.
- La tabla `gold.data_quality_results` muestra status `pass` para todos los checks de esa `load_date`.
- Las tablas `bronze.raw_*`, `silver.*` y `gold.fact_*` contienen datos con la `load_date` reprocesada y un `loaded_at` reciente.
- El linaje en `silver.lineage_events` registra las transiciones bronze silver y silver gold para esa ejecucion.
- Verificar en Grafana (dashboard "Pipeline Admin") que los datos aparecen correctamente.

## Si algo falla

- **El DAG `energy_production_bronze` falla:** revisar los logs en Airflow. Corregir la fuente y re-ejecutar el backfill. No se necesita rollback porque el delete-and-insert es idempotente.

- **El DAG `energy_silver` falla por checks de calidad:** revisar los resultados en `gold.data_quality_results`. Identificar que check falló, corregir la fuente si corresponde, y re-ejecutar.

- **El DAG `energy_gold` falla:** generalmente por falta de match en JOINs entre silver y dimensiones gold. Verificar que los datos en silver son correctos. Re-ejecutar el backfill.

- **Rollback:** no es necesario en la mayoria de los casos porque la estrategia delete-and-insert es idempotente. Si se necesita revertir a los datos anteriores de esa fecha, re-ejecutar el backfill con la fuente original.

## Consideraciones no funcionales

- **Idempotencia:** el pipeline usa delete-and-insert por `load_date`, por lo que ejecutar el mismo backfill multiples veces produce el mismo resultado sin duplicar datos.
- **Costo:** en la EC2 actual no hay costo adicional por backfill mas allá del tiempo de comput.
- **Observabilidad:** cada ejecución queda registrada en la UI de Airflow con logs por tarea, y los checks de calidad se persisten en `gold.data_quality_results`.

---

## Decisión funcional

**Decisión: el pipeline valida completeness y validity de las claves primarias en silver antes de promover datos a gold.**

Hay un check que verifica que las claves primarias no sean null en `silver.produccion`. Esta validación es crítica desde la perspectiva del data engineer porque un registro sin clave primaria no puede unirse a la dimension `dim_pozo` en gold, lo que generaria filas pérdidas en la fact table o errores silenciosos en los reportes de BI. Si el check falla, el pipeline se detiene y los datos no avanzan a gold.

## Decisión no funcional

**Decisión: solo se permite una ejecucion del pipeline a la vez y si una tarea falla, se reintenta esperando cada vez mas tiempo entre intentos (backoff exponencial).**

Se limita a una ejecucion a la vez porque el pipeline borra y recarga tablas en gold. Si dos ejecuciones corrieran en paralelo, una podria borrar datos que la otra esta escribiendo, dejando las tablas en un estado inconsistente. Es mas lento, pero garantiza que los datos siempre quedan correctos.

El backoff exponencial significa que si una tarea falla, el primer reintento espera 2 minutos, el segundo espera mas, y asi sucesivamente. Esto evita que ante un problema temporal, los reintentos automaticos lo sobrecarguen aún más. La EC2 t3.large tiene recursos limitados y todos los servicios (Airflow, PostgreSQL, Grafana) comparten la misma máquina.