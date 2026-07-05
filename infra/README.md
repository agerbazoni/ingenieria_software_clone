# Observabilidad local

## Servicios

- API: `http://localhost:8000`
- Healthcheck: `http://localhost:8000/health`
- Métricas Prometheus: `http://localhost:8000/metrics`
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000`
- Alertmanager: `http://localhost:9093`
- Alert receiver local: `http://localhost:8085/alerts/latest`
- Airflow: `http://localhost:8080`

## Acceso a Grafana

- Usuario: `admin`
- Password: `admin`

## Acceso a Airflow

- Usuario: `admin`
- Password: `admin`
- DAG principal: `medallion_wells_pipeline`

Airflow se levanta desde este directorio con:

```bash
docker compose up airflow-init
docker compose up -d airflow-webserver airflow-scheduler
```

La documentacion completa de orquestacion, fuentes S3/RDS y backfill esta en
`../docs/orchestration-airflow.md`.

Grafana queda provisionado con:

- datasource de Prometheus
- dashboard `API Observability`
- dashboard `Monitoring Overview`

## Qué métricas expone la API

- requests totales por método, path y status code
- latencia por endpoint
- requests en progreso
- excepciones no controladas
- requests agrupadas por `X-Client-System`
- métricas específicas del endpoint `/api/v1/forecast`
- métricas de proceso como CPU, memoria e I/O

## Alertas configuradas

- `ApiDown`
- `ApiAvailabilityBelowObjective`
- `ApiErrorRateHigh`
- `ForecastLatencySLOBreach`

Las alertas se envían al receiver local para inspección rápida en:

```bash
curl http://localhost:8085/alerts/latest
```

## Smoke test manual

Podés generar tráfico y etiquetas de consumidor con un request como este:

```bash
curl "http://localhost:8000/api/v1/forecast?id_well=POZO-001&date_start=2024-01-01&date_end=2024-03-01" \
  -H "X-API-Key: $API_KEY" \
  -H "X-Client-System: manual-smoke"
```
