# Uso de Trivy para escaneo de vulnerabilidades de imágenes Docker en CI

## Context and Problem Statement

Se quiere que las imágenes Docker sean escaneadas por vulnerabilidades como parte del pipeline de CI. Se requiere integrar una herramienta de análisis de vulnerabilidades en el pipeline de GitHub Actions para escanerar la imagen construida antes de su envío a ECR, falle el pipeline ante vulnerabilidades críticas con parche disponible, y no tenga costo adicional.

## Decision Drivers

* Se establece explícitamente el requerimiento de escaneo de vulnerabilidades en el pipeline de CI.
* El pipeline debe fallar automáticamente ante vulnerabilidades de severidad `CRITICAL` o `HIGH` con parche disponible, impidiendo que imágenes vulnerables lleguen a ECR.
* Costo cero: la herramienta debe ser de código abierto.

## Considered Options

* **Opción A (elegida):** Trivy integrado en el pipeline de CI.
* **Opción B:** Amazon Inspector (escaneo en ECR post-push).
* **Opción C:** Sin escaneo de vulnerabilidades.

## Decision Outcome

Opción elegida: A, porque ofrece integración trivial en GitHub Actions mediante una Action oficial, detecta vulnerabilidades en paquetes del sistema operativo y librerías de aplicación, falla el pipeline ante vulnerabilidades `CRITICAL`/`HIGH` y es gratuito.

### Consequences

* **Bueno**, porque la integración requiere configuración mínima en el pipeline de CI.
* **Bueno**, porque detecta vulnerabilidades en paquetes del sistema operativo y librerías de aplicación.
* **Bueno**, porque el pipeline falla ante vulnerabilidades de severidad `CRITICAL` o `HIGH`, garantizando que ninguna imagen con vulnerabilidades conocidas y corregibles llegue a ECR.
* **Bueno**, porque es una herramienta de código abierto, sin costo adicional.
* **Neutral**, porque ignora vulnerabilidades en dependencias sin parche disponible, lo que puede dar una falsa sensación de seguridad en dependencias desactualizadas sin solución conocida.
* **Malo**, porque el escaneo agrega tiempo al pipeline de CI.

### Confirmation

La integración se verifica en `.github/workflows/ci.yml` en el step `aquasecurity/trivy-action` con los parámetros `vuln-type: 'os,library'`, `severity: 'CRITICAL,HIGH'`, `exit-code: '1'` e `ignore-unfixed: true`. El step se ejecuta sobre la imagen construida localmente antes del push a ECR.

## Pros and Cons of the Options

### Opción A — Trivy

* **Bueno**, porque la integración en GitHub Actions es trivial.
* **Bueno**, porque detecta vulnerabilidades en paquetes del SO y librerías de aplicación.
* **Bueno**, porque el pipeline falla ante vulnerabilidades `CRITICAL`/`HIGH` con parche disponible, garantizando que no lleguen a producción.
* **Bueno**, porque es de código abierto, sin costo adicional.
* **Neutral**, porque puede ignorar vulnerabilidades reales en dependencias sin parche disponible.
* **Malo**, porque añade tiempo al pipeline de CI.

### Opción B — Amazon Inspector

* **Bueno**, porque el escaneo ocurre directamente en ECR, sin necesidad de configurar una Action adicional en el pipeline.
* **Bueno**, porque la integración con AWS IAM es nativa, sin credenciales adicionales.
* **Malo**, porque el escaneo ocurre post-push a ECR, lo que significa que una imagen vulnerable ya fue subida al registro antes de ser detectada.
* **Malo**, porque tiene un costo adicional por imagen escaneada.

### Opción C — Sin escaneo

* **Bueno**, porque elimina la complejidad de configuración y el tiempo adicional en el pipeline.
* **Malo**, porque imágenes con vulnerabilidades conocidas y corregibles podrían desplegarse en producción sin detección automatizada.