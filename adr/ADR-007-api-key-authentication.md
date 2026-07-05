# Autenticación de la API mediante API Key almacenada en GitHub Secrets

## Context and Problem Statement

La API REST debe ser accesible únicamente por los sistemas autorizados. Se requiere un mecanismo de autenticación que impida el acceso no autorizado, que no exponga credenciales en el repositorio de código fuente ni en los logs del servidor.

## Decision Drivers

* Seguridad básica de la API: solo los sistemas autorizados deben poder consumirla.
* No exposición de credenciales en el repositorio de código fuente ni en el historial de git.
* La rotación de credenciales debe ser posible sin modificar el código fuente.
* Simplicidad de implementación.

## Considered Options

* **Opción A (elegida):** API Key en header HTTP (`X-API-Key`) almacenada como GitHub Secret e inyectada como variable de entorno en CI/CD.
* **Opción B:** API Key hardcodeada en el código fuente.
* **Opción C:** Sin autenticación.

## Decision Outcome

Opción elegida: A, porque la clave nunca aparece en el historial de git, se inyecta como variable de entorno en tiempo de ejecución vía pipeline de CD, su rotación se realiza en un único lugar sin modificar el código, y cumple el mecanismo de autenticación (HTTP 403 ante requests sin `X-API-Key` válida).

### Consequences

* **Bueno**, porque la API Key nunca aparece en el historial de git, eliminando el riesgo de exposición accidental ante colaboradores con acceso de lectura al repositorio.
* **Bueno**, porque los consumidores externos sin la API Key válida reciben HTTP 403.
* **Bueno**, porque el cambio de la API Key se realiza en un único lugar (GitHub Secrets) sin modificar el código fuente.
* **Bueno**, porque el valor se inyecta en la instancia EC2 como variable de entorno al momento del despliegue vía SSM, sin que quede persistido en logs o archivos del servidor.
* **Malo**, porque si el secret es comprometido, debe rotarse manualmente y redesplegar.

### Confirmation

La implementación se verifica en `src/modulo_apis/auth.py`: la función de validación lee la variable de entorno `API_KEY` y la compara con el header `X-API-Key` de cada request. Los endpoints `/api/v1/forecast` y `/api/v1/wells` responden con HTTP 403 ante requests sin `X-API-Key` válida. El secret `API_KEY` se verifica en la configuración de GitHub Secrets del repositorio.

## Pros and Cons of the Options

### Opción A — API Key en GitHub Secrets

* **Bueno**, porque la API Key nunca aparece en el historial de git ni en el código fuente.
* **Bueno**, porque los consumidores sin la API Key válida reciben HTTP 403 Forbidden, cumpliendo el requerimiento de la Adenda Técnica.
* **Bueno**, porque la rotación se realiza en un único lugar sin modificar el código.
* **Bueno**, porque el valor se inyecta en EC2 como variable de entorno sin persistirse en logs o archivos del servidor.
* **Neutral**, porque es un mecanismo básico; suficiente para la Fase 1 pero limitado para casos de uso más complejos.
* **Malo**, porque la rotación ante un compromiso requiere intervención manual y redespliegue; no hay expiración automática.

### Opción B — API Key hardcodeada en el código fuente

* **Bueno**, porque la configuración es trivial.
* **Malo**, porque cualquier colaborador con acceso de lectura al repositorio puede ver la API Key en el historial de git, incluso después de ser eliminada del código.
* **Malo**, porque la rotación de la API Key requiere modificar el código fuente, crear un commit, y redesplegar.
* **Malo**, porque incumple el principio de no exposición de credenciales en el repositorio de código fuente.

### Opción C — Sin autenticación

* **Bueno**, porque elimina completamente la complejidad de implementación y gestión de credenciales.
* **Malo**, porque cualquier actor externo con acceso a la IP pública de la instancia puede consumir la API sin restricciones.
* **Malo**, porque incumple el requerimiento de seguridad de la adenda tecnica de la primera fase.