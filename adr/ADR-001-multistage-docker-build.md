# Uso de Docker con build multi-stage para la imagen de producción

## Context and Problem Statement

El proyecto requiere contenerizar la API REST para garantizar portabilidad y reproducibilidad del entorno de ejecución entre desarrollo, CI y producción. Es necesario definir una estrategia de construcción de la imagen Docker que optimice su tamaño, garantice builds reproducibles y produzca un artefacto inmutable versionado por commit SHA almacenado en el registro de imágenes.

## Decision Drivers

* Portabilidad y reproducibilidad del entorno de ejecución entre desarrollo, CI y producción.
* Reducción del tamaño de la imagen de producción para minimizar la superficie de ataque y el tiempo de transferencia desde ECR.
* La imagen debe ser versionada por SHA de commit para garantizar reproducibilidad de despliegues.
* Las herramientas de build (pip, setuptools, wheel, Poetry) no deben incluirse en la imagen de producción.

## Considered Options

* **Opción A (elegida):** Docker con build multi-stage: etapa `builder` (instala dependencias con Poetry) e imagen final (solo copia el virtualenv).
* **Opción B:** Docker con build de una sola etapa.

## Decision Outcome

Opción elegida: A, porque produce una imagen de producción significativamente más liviana al excluir las herramientas de build, garantiza paridad de entornos entre desarrollo, CI y producción, y genera un artefacto inmutable versionado por SHA de commit almacenado en ECR.

### Consequences

* **Bueno**, porque la imagen de producción no incluye herramientas de build, reduciendo su tamaño y superficie de ataque.
* **Bueno**, porque garantiza paridad de entornos entre desarrollo local, CI y producción, eliminando los errores de que funciona en una máquina y en otra no.
* **Bueno**, porque el artefacto Docker inmutable versionado por SHA de commit almacenado en ECR garantiza trazabilidad y reproducibilidad de cada despliegue.
* **Neutral**, porque el Dockerfile es ligeramente más complejo que un build de etapa única, aunque la diferencia es mínima.

### Confirmation

La estrategia multi-stage se verifica en `infra/Dockerfile`: la etapa `builder` instala las dependencias mediante Poetry y la imagen final copia únicamente el virtualenv resultante. La imagen se construye en el pipeline de CI y se almacena en ECR etiquetada con el SHA del commit.

## Pros and Cons of the Options

### Opción A — Docker multi-stage

* **Bueno**, porque la imagen de producción es significativamente más liviana al no incluir herramientas de build.
* **Bueno**, porque garantiza paridad de entornos entre desarrollo local, CI y producción.
* **Bueno**, porque produce un artefacto inmutable versionado por SHA de commit almacenado en ECR, garantizando trazabilidad.
* **Neutral**, porque el Dockerfile es ligeramente más complejo que un build de etapa única; la curva de aprendizaje es baja.

### Opción B — Docker con build de una sola etapa

* **Bueno**, porque el Dockerfile es más simple y fácil de leer.
* **Bueno**, porque el tiempo de build es ligeramente menor al no ejecutar dos etapas diferenciadas.
* **Malo**, porque la imagen resultante incluye las herramientas de build, aumentando el tamaño de la imagen.
* **Malo**, porque las dependencias de desarrollo pueden filtrarse accidentalmente a la imagen de producción si no se gestiona explícitamente.