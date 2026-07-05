# Uso de Poetry como gestor de dependencias Python

## Context and Problem Statement

El proyecto requiere un gestor de dependencias Python que garantice builds reproducibles entre los entornos de desarrollo, CI y producción, que separe explícitamente las dependencias de producción de las de desarrollo, y que permita instalar únicamente las dependencias necesarias en la imagen Docker de producción.

## Decision Drivers

* Reproducibilidad de builds: el entorno de dependencias debe ser idéntico entre desarrollo local, CI y producción.
* Separación entre dependencias de producción y de desarrollo.
* Integración con herramientas de análisis estático (`pre-commit`, linters) en el pipeline de CI.
* Portabilidad y reproducibilidad del entorno de ejecución.

## Considered Options

* **Opción A (elegida):** Poetry con `pyproject.toml` y `poetry.lock`.
* **Opción B:** pip con `requirements.txt`.

## Decision Outcome

Opción elegida: A, porque provee resolución de dependencias determinística mediante `poetry.lock` (garantizando builds reproducibles), separación entre dependencias de producción (`[tool.poetry.dependencies]`) y de desarrollo (`[tool.poetry.group.dev.dependencies]`), e integración directa con `pre-commit` para análisis estático en el pipeline de CI.

### Consequences

* **Bueno**, porque la resolución de dependencias mediante `poetry.lock` garantiza builds reproducibles entre desarrollo, CI y producción.
* **Bueno**, porque la separación entre dependencias de producción y de desarrollo permite instalar solo las necesarias en la imagen Docker.
* **Bueno**, porque la integración con `pre-commit` facilita el análisis estático en el pipeline de CI sin configuración adicional.

### Confirmation

La configuración se verifica en `pyproject.toml`: las secciones `[tool.poetry.dependencies]` (dependencias de producción) y `[tool.poetry.group.dev.dependencies]` (dependencias de desarrollo) están separadas. El `Dockerfile` multi-stage instala únicamente las dependencias de producción con `poetry install --only main`. El `poetry.lock` garantiza versiones fijas en todos los entornos.

## Pros and Cons of the Options

### Opción A — Poetry

* **Bueno**, porque la resolución de dependencias mediante `poetry.lock` garantiza builds reproducibles entre entornos.
* **Bueno**, porque la separación entre dependencias de producción y de desarrollo permite instalar solo las necesarias en la imagen Docker de producción.
* **Bueno**, porque la integración directa con `pre-commit` facilita el análisis estático en CI.

### Opción B — pip + requirements.txt

* **Bueno**, porque es la herramienta estándar de Python y ampliamente conocida.
* **Bueno**, porque la integración con cualquier herramienta del ecosistema Python está garantizada.
* **Malo**, porque no resuelve dependencias transitivas sin usar `pip-compile` o herramientas adicionales.
* **Malo**, porque la separación entre dependencias de producción y desarrollo requiere mantener múltiples archivos.