# TP Integrador - Ingenieria de Software

Sistema de integración de datos de producción de hidrocarburos en Argentina. Extrae datos públicos del sector energético, los transforma mediante arquitectura medallion y los expone a través de una API REST, dashboards de BI y una plataforma de gobierno de datos.

### Componentes principales

| Componente | Tecnologia | Proposito |
|-----------|-----------|-----------|
| API REST | FastAPI + Uvicorn | Consulta de pozos y forecast de producción |
| Orquestacion | Apache Airflow 2.9.1 | DAGs como código, backfill, retries |
| Data Warehouse | PostgreSQL 16 | Almacenamiento en capas bronze/silver/gold |
| BI | Grafana 12.4 | Dashboards de producción y monitoreo de pipeline |
| Gobierno de datos | OpenMetadata 1.4.8 | Catálogo de tablas, lineage tabla a tabla |
| Observabilidad | Prometheus + Alertmanager | Métricas de la API y alertas |
| CI/CD | GitHub Actions | Tests, escaneo Trivy, deploy canary a EC2 |

### Modelo de datos (Gold - Modelo estrella)

**Fact table:** `gold.fact_produccion` — grano: un registro por pozo por mes.

**Dimensiones:**
- `gold.dim_tiempo` — periodo, anio, mes, trimestre, semestre
- `gold.dim_pozo` — id, sigla, profundidad, coordenadas, clasificacion
- `gold.dim_empresa` — id, nombre, sigla
- `gold.dim_ubicacion` — cuenca, provincia, area
- `gold.dim_formacion` — formacion geologica

Las dimensiones usan surrogate keys (identity) y SCD Type 1 (sobrescritura).

## Deploy local

### Prerrequisitos

- Docker y Docker Compose instalados.
- Puertos 8000, 3000, 8080, 8585, 9090 y 9093 disponibles.

### Levantar todos los servicios

```bash
# Clonar el repositorio
git clone <repo-url>
cd TP-integrador-de-Ing-de-SW/infra

# Crear variable de entorno requerida
export API_KEY=...

# Levantar la infraestructura completa
docker compose up -d

# Verificar que los servicios estan healthy
docker compose ps
```

El primer inicio tarda de 3 a 5 minutos porque Airflow y OpenMetadata ejecutan
migraciones de base de datos. Verificar con:

```bash
# Esperar a que Airflow este listo
docker compose logs -f airflow-init

# Esperar a que OpenMetadata este listo
docker compose logs -f openmetadata-init
```

### Servicios disponibles tras el deploy

| Servicio | URL | Credenciales |
|----------|-----|-------------|
| API REST (docs) | http://localhost:8000/docs | API Key: valor de `$API_KEY` |
| Airflow | http://localhost:8080 | admin / admin |
| Grafana | http://localhost:3000 | admin / admin |
| OpenMetadata | http://localhost:8585 | admin@openmetadata.org / admin |
| Prometheus | http://localhost:9090 | - |
| Alertmanager | http://localhost:9093 | - |

### Detener los servicios

```bash
docker compose down # detiene sin borrar datos
docker compose down -v # detiene y borra volumenes (datos)
```

## Guia de uso

### API REST

La API expone datos de pozos y forecast de produccion con autenticacion por
API Key.

```bash
# Health check (sin autenticacion)
curl http://localhost:8000/health

# Consultar pozos
curl -H "X-API-Key: abcdef12345" "http://localhost:8000/api/v1/wells?date_query=2024-01-01"

# Consultar forecast
curl -H "X-API-Key: abcdef12345" "http://localhost:8000/api/v1/forecast?id_well=WELL001&date_start=2024-01-01&date_end=2024-12-31"
# Una consulta forecast que se puede probar:
curl -H "X-API-Key: abcdef12345" "http://3.132.147.252:8000/api/v1/forecast?id_well=YPF.Nq.LLL-586&date_start=2024-01-01&date_end=2024-03-01"
```

Las fechas deben estar en formato `YYYY-MM-DD`. La documentación interactiva (Swagger) esta disponible en `/docs`.

### Ejecutar el pipeline de datos

1. Abrir Airflow en `http://localhost:8080`.
2. Activar los DAGs del pipeline de energia (`energy_production_bronze`, `energy_silver`, `energy_gold`) con toggle ON.
3. Ejecutar en orden: primero bronze, luego silver, luego gold.
4. Monitorear el progreso en la vista Grid o Graph de cada DAG.

### Consultar dashboards de BI

1. Abrir Grafana en `http://localhost:3000`.
2. Ir a Dashboards y seleccionar:
   - **Produccion de Energia - Gold:** producción por empresa, provincia y periodo con filtros interactivos.
   - **Pipeline Admin:** estado del pipeline, última carga, checks de calidad.
   - **API Observability:** métricas de latencia y throughput de la API.
   - **Monitoring Overview:** estado general del sistema.

### Consultar gobierno de datos y lineage

1. Abrir OpenMetadata en `http://localhost:8585`.
2. Buscar una tabla (ej. `fact_produccion`) en el buscador.
3. Ver la pestaña "Lineage" para navegar el linaje tabla a tabla (bronze -> silver -> gold).
4. Ver la pestaña "Schema" para consultar columnas y tipos de datos.

## Actualizacion de workflows

### Modificar un DAG existente

1. Editar el archivo correspondiente en `dags/` (ej. `energy_gold.py`).
2. Hacer commit y push. El CI ejecuta tests y linting automaticamente.
3. En produccion (EC2), el DAG se actualiza automaticamente porque Airflow monta el directorio `dags/` como volumen.
4. En Airflow UI, verificar que el DAG refleja los cambios (puede tardar 30 segundos en refrescar).

### Agregar un nuevo DAG

1. Crear un nuevo archivo `.py` en `dags/`.
2. Definir el DAG usando el decorador `@dag` de Airflow.
3. Seguir el patron del DAG existente: `DEFAULT_ARGS` con retries y backoff, `_warehouse_connection()` para acceso al warehouse.
4. Hacer commit, push, y verificar en Airflow que el nuevo DAG aparece.

### Reprocesamiento historico (backfill)

```bash
# Reprocesar una fecha especifica (ejecutar para cada DAG en orden)
docker compose exec airflow-webserver \
  airflow dags backfill energy_production_bronze \
    --start-date 2024-06-15 \
    --end-date 2024-06-15 \
    --reset-dagruns
```

Ver el [runbook de data engineer](docs/runbooks/data-engineer.md) para el
procedimiento completo.

## Documentacion

| Documento | Descripcion |
|-----------|-------------|
| [ADRs](adr/) | Decisiones arquitectonicas del proyecto |
| [Runbook Data Engineer](docs/runbooks/data-engineer.md) | Procedimiento de backfill y reprocesamiento |
| [Runbook Usuario BI](docs/runbooks/bi-user.md) | Consulta y validación de datos en Grafana |

## Video

https://drive.google.com/drive/folders/1djoj5g7GQK3USVwVydcTrwOydsB7cv_6?usp=sharing
