# Architecture Decision Records

Este directorio contiene los ADRs del TP.

## Índice

| ADR | Título |
|-----|--------|
| [ADR-001](ADR-001-multistage-docker-build.md) | Uso de Docker con build multi-stage para la imagen de producción |
| [ADR-002](ADR-002-github-actions-cicd.md) | Uso de GitHub Actions como plataforma de CI/CD |
| [ADR-003](ADR-003-amazon-ecr.md) | Uso de Amazon ECR como registro de imágenes Docker |
| [ADR-004](ADR-004-single-ec2-instance.md) | Uso de una única instancia EC2 para alojar todos los servicios |
| [ADR-005](ADR-005-elastic-ip.md) | Asignación de Elastic IP estática a la instancia EC2 |
| [ADR-006](ADR-006-trivy-image-scanning.md) | Uso de Trivy para escaneo de vulnerabilidades de imágenes Docker en CI |
| [ADR-007](ADR-007-api-key-authentication.md) | Autenticación de la API mediante API Key almacenada en GitHub Secrets |
| [ADR-008](ADR-08-poetry-dependency-management.md) | Uso de Poetry como gestor de dependencias Python |
| [ADR-009](ADR-09-canary-deployment.md) | Estrategia de despliegue canary secuencial con rollback automático en EC2 |
| [ADR-010](ADR-010-aws-ssm-deployment.md) | Uso de AWS SSM Run Command para ejecutar scripts de despliegue en EC2 |
| [ADR-011](ADR-011-airflow-orchestration.md) | Uso de Apache Airflow como orquestador de workflows de datos |
| [ADR-012](ADR-012-medallion-architecture.md) | Uso de arquitectura Medallion (Bronze / Silver / Gold) para el procesamiento de datos |
| [ADR-013](ADR-013-full-refresh-load-strategy.md) | Estrategia de carga Full Refresh por fecha logica (delete-and-insert) |
| [ADR-014](ADR-014-star-schema-dimensional-model.md) | Modelo dimensional estrella para la capa Gold del data warehouse |
| [ADR-015](ADR-015-persistent-data-quality.md) | Chequeos de calidad de datos persistidos con consecuencia operativa |
| [ADR-016](ADR-016-openmetadata-data-governance.md) | Uso de OpenMetadata como plataforma de gobierno de datos |

## Formato

Cada ADR sigue la estructura:
- **Context and Problem Statement**: el problema que motivó la decisión.
- **Decision Drivers**: factores que guían la elección.
- **Considered Options**: alternativas evaluadas.
- **Decision Outcome**: la opción elegida y su justificación.
- **Consequences**: trade-offs positivos y negativos.
- **Pros and Cons of the Options**: análisis detallado de cada alternativa.