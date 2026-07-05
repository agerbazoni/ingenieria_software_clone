# Uso de Amazon ECR como registro de imágenes Docker

## Context and Problem Statement

El pipeline de CI/CD construye una imagen Docker de la API en cada ejecución y debe almacenarla en un registro accesible desde la instancia EC2 en AWS. Se requiere un registro privado que se integre con IAM para evitar la gestión de credenciales de Docker, con latencia mínima de pull desde EC2 y costo acorde al volumen de imágenes del proyecto.

## Decision Drivers

* El registro debe ser privado para evitar la exposición pública de la imagen de la API.
* La autenticación con el registro debe integrarse con el rol IAM del pipeline (OIDC) y de la instancia EC2, sin credenciales adicionales.
* Costo mínimo dentro de las restricciones presupuestarias del proyecto.
* La infraestructura ya está en AWS (`us-east-2`).

## Considered Options

* **Opción A (elegida):** Amazon ECR (Elastic Container Registry) privado en la región `us-east-2`.
* **Opción B:** Docker Hub (registro público gratuito o privado de pago).
* **Opción C:** GitHub Container Registry (GHCR).

## Decision Outcome

Opción elegida: A, porque es el registro privado con integración nativa con IAM y OIDC, latencia de pull mínima al estar en la misma región que la instancia EC2, y casi sin costo para el volumen de imágenes de la primera fase. Elimina la necesidad de gestionar credenciales de Docker Hub separadas.

### Consequences

* **Bueno**, porque el registro privado en ECR garantiza que la imagen no es accesible públicamente sin autenticación IAM.
* **Bueno**, porque la integración nativa con IAM y OIDC elimina la necesidad de credenciales de Docker Hub almacenadas como secrets en GitHub.
* **Bueno**, porque la latencia de pull de la imagen es mínima al estar el registro en la misma región (`us-east-2`) que la instancia EC2.
* **Malo**, porque en caso de migrar a otro proveedor cloud, el registro debería ser reemplazado por una alternativa equivalente.

### Confirmation

El registro se verifica en la consola de AWS ECR en la región `us-east-2`. El pipeline de CI (`ci.yml`) usa `aws-actions/amazon-ecr-login` para autenticarse y hace push de la imagen etiquetada con el SHA del commit. El pipeline de CD (`cd.yml`) hace pull de la misma imagen para el despliegue en EC2.

## Pros and Cons of the Options

### Opción A — Amazon ECR

* **Bueno**, porque el registro privado sin costo adicional significativo para el volumen de imágenes de la primera fase.
* **Bueno**, porque la integración nativa con IAM y OIDC evita la gestión de credenciales de Docker Hub.
* **Bueno**, porque la latencia de pull es mínima al estar en la misma región que la instancia EC2.
* **Malo**, porque en caso de migrar a otro proveedor cloud, el registro debería ser reemplazado.

### Opción B — Docker Hub

* **Bueno**, porque es el registro de contenedores más conocido y con mayor adopción en la industria.
* **Bueno**, porque el plan gratuito incluye un repositorio privado sin costo adicional.
* **Malo**, porque el plan gratuito impone límites de pull rate.
* **Malo**, porque requiere almacenar credenciales de Docker Hub como secrets adicionales en GitHub.

### Opción C — GitHub Container Registry (GHCR)

* **Bueno**, porque la integración con GitHub Actions no requiere configuración adicional de autenticación en el pipeline.
* **Bueno**, porque el costo es mínimo para repositorios privados bajo el plan GitHub actual del proyecto.
* **Malo**, porque la autenticación desde la instancia EC2 requiere un token de deploy almacenado como secret, a diferencia de ECR que usa el rol IAM de la instancia directamente.
* **Malo**, porque la latencia de pull desde EC2 es mayor que desde ECR en la misma región.