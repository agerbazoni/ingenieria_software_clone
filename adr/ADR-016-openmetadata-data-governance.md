# Uso de OpenMetadata como plataforma de gobierno de datos

## Context and Problem Statement

La adenda requiere una plataforma de gobierno de datos que permita ver los workflows de extracción, los datos en el warehouse, la última actualización de los datos, y navegar el linaje a nivel tabla.

## Decision Drivers

* Debe permitir navegar linaje a nivel tabla (bronze -> silver -> gold).
* Debe catalogar las tablas del warehouse con sus columnas y metadata.
* Debe poder ejecutarse en Docker Compose junto al stack existente en una única EC2.
* Debe ser de código abierto y tener una UI web accesible.
* Debe poder integrarse con PostgreSQL como fuente de metadata.

## Considered Options

* **Opción A (elegida):** OpenMetadata con MySQL como metadata store y Elasticsearch para busqueda.
* **Opción B:** DataHub con MySQL/PostgreSQL y Elasticsearch.

## Decision Outcome

Opción elegida: A, se eligió sobre DataHub por distintas razones: 
* La API REST para registrar servicios, schemas, tablas y linaje es mas directa (`ingest_warehouse.py` registra todo el catálogo sin necesidad de un framework separado).
* Requiere menos contenedores (server, MySQL, Elasticsearch) mientras que DataHub necesita además Kafka, Schema Registry y un frontend separado, lo que consume mas recursos en la EC2.

La integración se implementa con dos scripts Python que corren como servicio en Docker Compose:
* `ingest_warehouse.py`: registra el servicio de base de datos, los schemas (bronze, silver, gold) y todas las tablas con sus columnas via API REST.
* `ingest_lineage.py`: inyecta 8 edges de linaje tabla a tabla (bronze -> silver -> gold dimensions -> gold fact).

### Consequences

* **Bueno**, porque la UI permite navegar el linaje completo en cualquier tabla.
* **Bueno**, porque el catálogo se registra automaticamente al hacer `docker compose up`, no requiere intervencion manual.
* **Bueno**, porque OpenMetadata muestra la última actualización de las tablas en su UI.
* **Malo**, porque OpenMetadata agrega 3 servicios al Docker Compose (server, MySQL, Elasticsearch) con consumo de RAM significativo.

### Confirmation

La decisión se verifica en:

* `infra/docker-compose.yml`: servicios `openmetadata-mysql`, `openmetadata-elasticsearch`, `openmetadata-init`, `openmetadata-server`,`openmetadata-catalog`, `openmetadata-ingestion`.
* `infra/openmetadata/ingest_warehouse.py`: registro de tablas via API.
* `infra/openmetadata/ingest_lineage.py`: linaje.

## Pros and Cons of the Options

### Opción A - OpenMetadata

* **Bueno**, porque tiene UI de linaje interactiva.
* **Bueno**, porque la API REST es simple y bien documentada.
* **Bueno**, porque cataloga automaticamente tablas, columnas, schemas y servicios.
* **Bueno**, porque requiere menos contenedores que DataHub.
* **Malo**, porque consume RAM significativa en una EC2 compartida.

### Opción B - DataHub

* **Bueno**, porque tiene un ecosistema maduro con ingestion desde multiples fuentes.
* **Malo**, porque requiere Kafka, Schema Registry, frontend y backend como servicios separados (incrementa la cantidad de contenedores).
* **Malo**, porque la ingestion de metadata requiere el framework `datahub-ingestion`, más complejo que llamadas REST directas.
* **Malo**, porque en una EC2 t3.large compartida con Airflow, Grafana y PostgreSQL, los servicios adicionales de DataHub exceden la memoria disponible.