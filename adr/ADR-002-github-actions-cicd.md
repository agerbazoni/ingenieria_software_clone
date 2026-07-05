# Uso de GitHub Actions como plataforma de CI/CD

## Context and Problem Statement

El proyecto requiere un pipeline de integración y entrega continua que automatice el ciclo de vida del software: linting, tests, build de imagen Docker, escaneo de vulnerabilidades y despliegue en la instancia EC2. La plataforma de CI/CD debe integrarse con el repositorio GitHub, autenticarse con AWS sin credenciales de larga duración y tener costo mínimo para un proyecto académico.

## Decision Drivers

* Automatización del ciclo de vida del software (CI/CD) para garantizar calidad y trazabilidad de cambios.
* La autenticación con AWS debe realizarse sin almacenar credenciales estáticas de larga duración como secrets.
* Disponibilidad de integraciones con herramientas del stack (Trivy, AWS ECR, SSM) sin necesidad de implementación custom.
* El repositorio de código fuente ya está alojado en GitHub.

## Considered Options

* **Opción A (elegida):** GitHub Actions con dos workflows: `ci.yml` (push/PR) y `cd.yml` (push a `main`).
* **Opción B:** GitLab CI con GitLab Runners.

## Decision Outcome

Opción elegida: A, porque la integración con el repositorio GitHub elimina la necesidad de infraestructura adicional de CI y la autenticación con AWS se realiza sin credenciales estáticas.

### Consequences

* **Bueno**, porque la integración nativa con GitHub no requiere infraestructura adicional de CI; el pipeline está en el mismo repositorio que el código.
* **Bueno**, porque la autenticación con AWS se realiza con rol IAM, eliminando la necesidad de almacenar credenciales AWS de larga duración como secrets.
* **Neutral**, porque migrar a GitLab CI o Cloud Build en el futuro requeriría reescribir los workflows.
* **Malo**, porque las ejecuciones en `ubuntu-latest` pueden cambiar de versión sin aviso.

### Confirmation

Los pipelines se verifican en `.github/workflows/ci.yml` (linting, tests, build de imagen y escaneo Trivy ejecutados en cada push/PR) y `.github/workflows/cd.yml` (despliegue automático al hacer push a `main` via AWS SSM). La autenticación OIDC se verifica en el bloque `aws-actions/configure-aws-credentials` con `role-to-assume`.

## Pros and Cons of the Options

### Opción A — GitHub Actions

* **Bueno**, porque la integración nativa con el repositorio GitHub no requiere infraestructura adicional de CI.
* **Bueno**, porque la autenticación con AWS vía OIDC elimina el manejo de credenciales estáticas de larga duración.
* **Neutral**, porque el vendor lock-in con GitHub es aceptable dado que el repositorio ya está en GitHub.
* **Malo**, porque las ejecuciones de `ubuntu-latest` pueden cambiar de versión; se mitiga fijando versiones de Actions.

### Opción B — GitLab CI

* **Bueno**, porque ofrece mayor control sobre las ejecuciones y pipelines más configurables.
* **Malo**, porque requiere migrar el repositorio de GitHub a GitLab.