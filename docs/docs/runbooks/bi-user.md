# Runbook: Consulta y validacion de datos de produccion en Grafana

## Propósito y disparador

Este procedimiento describe cómo un usuario de BI accede a los dashboards de producción de hidrocarburos en Grafana, interpreta los datos, verifica su calidad, y solicita un reprocesamiento si detecta anomalias. Se ejecuta cuando:

- Se necesita revisar los datos de producción para un reporte periodico.
- Un stakeholder pide un corte de datos por empresa, provincia o periodo.
- Se sospecha que los datos estan desactualizados o son incorrectos.
- Se necesita validar que una carga reciente se refleja correctamente en los dashboards.

## Rol y prerrequisitos

**Rol:** Usuario de BI (analista de datos, data PM, data owner)

**Prerrequisitos:**

- Acceso a un navegador web con conectividad a la instancia EC2.
- URL de Grafana: `http://3.132.147.252:3000`.
- Credenciales de Grafana: `admin` / `admin`.
- URL de OpenMetadata: `http://3.132.147.252:8585`.
- Credenciales de OpenMetadata: `admin@openmetadata.org` / `admin`.

## Pasos

1. **Acceder a Grafana:**
   - Abrir el navegador y buscar `http://3.132.147.252:3000`.
   - Iniciar sesión con las credenciales provistas.
   - En el menú lateral, ir a Dashboards.

2. **Abrir el dashboard de produccion:**
   - Seleccionar el dashboard "Produccion de Energia - Gold".
   - Este dashboard muestra los datos de la capa gold del warehouse, que es la fuente de verdad para analisis.

3. **Aplicar filtros según la consulta necesaria:**
   - **Empresa:** usar el dropdown `empresa` en la parte superior para filtrar por operadora.
   - **Provincia:** usar el dropdown `provincia` para filtrar por región geográfica.
   - **Rango temporal:** ajustar el selector de fechas (esquina superior derecha) al periodo deseado.

4. **Verificar la frescura de los datos:**
   - Abrir el dashboard "Pipeline Admin" desde el menú de Dashboards.
   - Revisar la ultima fecha de carga (`load_date`) y la hora de carga (`loaded_at`).

5. **Verificar la calidad de los datos:**
   - En el mismo dashboard "Pipeline Admin", revisar la sección de data quality.
   - Verificar que todos los checks muestran status `pass` para la última `load_date`.
   - Si algún check muestra `fail`, los datos de esa fecha no fueron promovidos a gold y los dashboards de producción muestran la última carga exitosa.

6. **Consultar datos específicos (opcional, para usuarios avanzados):**
   - En Grafana, ir a Explore (ícono de brujula en el menú lateral).
   - Seleccionar el datasource `warehouse`.
   - Ejecutar queries SQL directamente contra las tablas gold:
     ```sql
     SELECT e.empresa, t.anio, t.mes,
            SUM(f.prod_pet) as total_petroleo,
            SUM(f.prod_gas) as total_gas
     FROM gold.fact_produccion f
     JOIN gold.dim_empresa e ON f.empresa_sk = e.empresa_sk
     JOIN gold.dim_tiempo t ON f.periodo = t.periodo
     GROUP BY e.empresa, t.anio, t.mes
     ORDER BY t.anio DESC, t.mes DESC;
     ```

7. **Revisar el linaje de los datos en OpenMetadata:**
   - Abrir OpenMetadata en `http://3.132.147.252:8585`.
   - Iniciar sesion (admin@openmetadata.org / admin).
   - Buscar la tabla `fact_produccion` en el catálogo.
   - Hacer click en la pestana "Lineage" para ver de dónde provienen los datos (silver.produccion -> gold.fact_produccion).

## Validación

La consulta fue exitosa si:

- Los dashboards muestran datos para el rango temporal y filtros seleccionados.
- Todos los checks de calidad de la ultima carga estan en `pass`.
- Los totales de producción son coherentes con reportes anteriores.
- El lineage en OpenMetadata muestra la cadena completa bronze -> silver -> gold.

## Si algo falla

- **Grafana no carga o muestra error de conexion.** Si el servicio esta caído, contactar al data engineer para que reinicie los servicios.

- **El dashboard muestra "No data":** verificar los filtros aplicados. Si no hay datos para ninguna combinación de filtros, puede ser que el pipeline no haya ejecutado todavia. Revisar el dashboard "Pipeline Admin" para ver el estado del último DAG run.

- **Los datos parecen incorrectos o desactualizados:** revisar la fecha de última carga en "Pipeline Admin". Si la carga falló, reportar al data engineer indicando:
  - Qué fecha tiene el último dato correcto.
  - Qué anomalia se observa (valores faltantes, numeros imposibles, etc.).

- **OpenMetadata no responde:** el servicio puede tardar ~2 minutos en iniciar. Si no responde, contactar al data engineer.

## Consideraciones no funcionales

- **Frescura:** los datos se actualizan mensualmente mediante el DAG `energy_pipeline` de Airflow. Los dashboards reflejan los datos de la última ejecución mensual del pipeline.
- **Disponibilidad:** Grafana y OpenMetadata corren como servicios Docker en la EC2. Si la instancia se reinicia, los servicios se levantan automaticamente. Los datos del warehouse persisten en volumenes Docker.
- **Calidad de dato:** los datos en gold pasaron 5 checks de calidad (schema, completeness, referential integrity). Si un check falla, los datos no llegan a gold y el dashboard muestra la última carga exitosa.
- **Seguridad:** el acceso a Grafana requiere autenticación. El usuario de BI solo tiene acceso de lectura a los dashboards pre-configurados y al datasource `warehouse` en modo lectura.
- **Gobernanza:** el catálogo de OpenMetadata documenta cada tabla, sus columnas y su lineage.

---

## Decision funcional

**Decision: exponer en el dashboard de producción las métricas agregadas por empresa, provincia y periodo mensual, usando la capa gold del modelo estrella como única fuente de datos.**

El usuario de BI necesita ver la produccion total de petróleo, gas y agua segmentada por los ejes de negocio que maneja: qué empresa opera, en qué provincia, y en qué periodo. Estas son las preguntas que recibe de stakeholders y que debe responder sin depender de un data engineer para escribir queries.

## Decision no funcional

**Decision: la frescura de los datos en el dashboard es mensual y no en tiempo real.**

Una carga mensual garantiza que los dashboards reflejan el último estado conocido, lo cual es suficiente para reportes periodicos. Intentar reducir la latencia a días o minutos agregaria complejidad operativa y costo de infraestructura.