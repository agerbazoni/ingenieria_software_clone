# Estrategia de despliegue canary secuencial con rollback automático en EC2

## Context and Problem Statement

El pipeline de CD debe desplegar nuevas versiones de la API en producción de forma segura, minimizando el riesgo de introducir una imagen defectuosa que deje el servicio fuera de línea. Dado que la infraestructura es una única instancia EC2, se necesita una estrategia que valide la nueva versión antes de reemplazar completamente la existente, con capacidad de revertir automáticamente ante fallos de healthcheck.

## Decision Drivers

* La ausencia múltiples instancias impide implementar un canary deployment distribuido.
* Se requiere validar que la nueva imagen arranca correctamente y responde al healthcheck antes de desplegar el stack completo.
* El rollback debe ser automático ante fallos de healthcheck, sin intervención manual.
* El pipeline usa AWS SSM para ejecutar comandos en EC2 sin acceso SSH directo.

## Considered Options

* **Opción A (elegida):** Despliegue canary secuencial en el mismo host (nueva imagen en puerto temporal (18080), validación de healthcheck, luego despliegue completo del stack). Rollback automático si algún healthcheck falla.

## Decision Outcome

Ocpión: A, permite validar la nueva imagen en el mismo host antes del despliegue completo, con costo cero de infraestructura adicional. El pipeline ejecuta la nueva imagen en el puerto 18080, verifica el endpoint `/health`, y solo si este responde correctamente avanza con el despliegue del stack completo. Si cualquier healthcheck posterior falla, el pipeline vuelve a la imagen anterior.

### Consequences

* **Bueno**, porque detecta imágenes defectuosas antes de afectar al stack de producción en el puerto 8000.
* **Bueno**, porque no requiere infraestructura adicional (sin segunda instancia).
* **Bueno**, porque el historial de imágenes en ECR (`.prev_image`) permite referenciar la imagen anterior para el rollback.
* **Malo**, porque el "canary" en este contexto no prueba la nueva versión bajo tráfico de producción real.

### Confirmation

La estrategia se implementa en `deploy` de `.github/workflows/cd.yml`:
1. Pull de la nueva imagen desde ECR.
2. Ejecución en puerto 18080: `docker run -d -p 18080:8000 ... $NEW_IMAGE`.
3. Healthcheck: `curl -f http://localhost:18080/health`.
4. Backup del `docker-compose.yml` actual y guardado de imagen previa en `.prev_image`.
5. Extracción e instalación del nuevo `infra/` desde la imagen.
6. `docker compose up -d --pull always`.
7. Healthchecks de todos los servicios.