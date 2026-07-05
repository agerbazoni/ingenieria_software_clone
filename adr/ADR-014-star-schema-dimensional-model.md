# Modelo dimensional estrella para la capa Gold del data warehouse

## Context and Problem Statement

Se requiere que el data warehouse use el modelo estrella y que exista documentaciÓn del modelo de datos incluyendo: grano de la fact table, dimensiones, surrogate keys donde aplique, y decision de SCD si las dimensiones cambian. Se necesita definir el esquema dimensional que servirá como fuente para Grafana y para los usuarios de BI.

## Decision Drivers

* Se exige un modelo estrella.
* El modelo debe ser consumible por usuarios no técnicos desde Grafana.
* Las dimensiones deben usar surrogate keys donde aplique.
* Se debe decidir el tipo de SCD si las dimensiones cambian.
* El modelo debe soportar consultas de producción de hidrocarburos filtradas por pozo, empresa, ubicación, formación y periodo temporal.

## Considered Options

* **Opción A (elegida):** Modelo estrella con fact table de produccion, cinco dimensiones (tiempo, pozo, empresa, ubicacion, formacion) y surrogate keys con SCD Type 1.
* **Opción B:** Modelo estrella con SCD Type 2.

## Decision Outcome

Opción elegida: A, modelo estrella con SCD Type 1.

### Esquema dimensional

**Fact table: `gold.fact_produccion`**
- **Grano:** un registro por pozo, por periodo mensual. Cada fila representa la producción de un pozo en un mes calendario específico.
- **Metricas:** `prod_pet`, `prod_gas`, `prod_agua`, `iny_agua`, `iny_gas`, `tef`, `vida_util`.
- **Foreign keys:** `pozo_sk`, `empresa_sk`, `ubicacion_sk`, `formacion_sk`, `periodo` (FK a `dim_tiempo`).

**Dimensiones:**

| Dimension | Surrogate Key | Clave natural | Atributos principales |
|-----------|--------------|---------------|----------------------|
| `gold.dim_tiempo` | `periodo` (date) | periodo | anio, mes, trimestre, semestre, nombre_mes |
| `gold.dim_pozo` | `pozo_sk` (identity) | idpozo | sigla, profundidad, coordenadas, clasificacion |
| `gold.dim_empresa` | `empresa_sk` (identity) | idempresa | empresa, sigla |
| `gold.dim_ubicacion` | `ubicacion_sk` (identity) | cuenca+provincia | cuenca, provincia, area |
| `gold.dim_formacion` | `formacion_sk` (identity) | formacion | formacion, formprod |

**Decision SCD:** Se utiliza **SCD Type 1** (sobrescritura). Cuando un atributo de dimensión cambia, se actualiza el registro existente. No se conserva historial de valores anteriores.

### Consequences

* **Bueno**, porque el modelo estrella es el estandar para BI y permite queries simples con JOINs directos entre fact y dimensiones.
* **Bueno**, porque las surrogate keys desacoplan la fact table de las claves naturales de la fuente, facilitando cambios futuros.
* **Bueno**, porque SCD Type 1 mantiene el modelo simple y el volumen de datos bajo.
* **Bueno**, porque Grafana puede montar dashboards con filtros por cada dimension de forma directa.
* **Malo**, porque SCD Type 1 pierde el historial de cambios en dimensiones.
* **Malo**, porque requiere mantener sincronizadas las surrogate keys entre las cargas.

### Confirmation

La decisión se verifica en:

* `infra/openmetadata/ingest_warehouse.py`: diccionario `TABLES` con las columnas de cada dimensión y fact table en gold.
* `infra/openmetadata/ingest_lineage.py`: linaje silver gold para cada dimensión y la fact table.
* `infra/grafana/dashboards/energy-production.json`: queries contra `gold.fact_produccion` con JOINs a dimensiones.

## Pros and Cons of the Options

### Opción A - Modelo estrella con SCD Type 1

* **Bueno**, porque es el modelo mas simple de implementar y consultar.
* **Bueno**, porque SCD Type 1 evita duplicar registros de dimensiones, lo cual simplifica los JOINs y el mantenimiento.
* **Malo**, porque si en el futuro se necesita analizar cómo era algo en el pasado, la información ya no está disponible.

### Opción B - Modelo estrella con SCD Type 2

* **Bueno**, porque preserva el historial completo de cambios en dimensiones.
* **Bueno**, porque permite análisis temporales sobre atributos de dimensiones.
* **Malo**, porque agrega columnas de versionado a cada dimensión.
* **Malo**, porque complica los JOINs (cada query debe filtrar por `is_current = true` o por rango de vigencia).