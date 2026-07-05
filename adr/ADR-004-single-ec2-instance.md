# Uso de una única instancia EC2 para alojar todos los servicios

## Context and Problem Statement

El sistema requiere desplegar múltiples componentes en AWS: la API REST, el stack de observabilidad y el servidor. Es necesario definir una estrategia de infraestructura de cómputo que equilibre costo, complejidad operativa y los requisitos de disponibilidad del proyecto para la primera fase.

## Decision Drivers

* Simplicidad operativa y reducción de costos: el proyecto opera bajo restricciones presupuestarias.
* Todos los componentes se orquestan mediante Docker Compose, lo que permite ejecutarlos en un único host sin necesidad de orquestación distribuida.
* Los requisitos de disponibilidad del proyecto no justifican una arquitectura multi-instancia con alta disponibilidad en esta fase.
* Simplicidad: la arquitectura debe optimizarse para el cambio y reducir la complejidad.
* No exposición de credenciales en el repositorio de código fuente.

## Considered Options

* **Opción A (elegida):** Una única instancia EC2 ejecutando todos los servicios via Docker Compose.
* **Opción B:** Múltiples instancias EC2 con separación de responsabilidades (API en una instancia, stack de observabilidad en otra).

## Decision Outcome

Opción elegida: A, porque maximiza la eficiencia de costos y la simplicidad operativa dentro de las restricciones del proyecto. El stack completo se orquesta con Docker Compose, eliminando la necesidad de una solución de orquestación distribuida. Los servicios se comunican por red interna Docker, reduciendo latencia y evitando costos de transferencia de datos entre instancias.

### Consequences

* **Bueno**, porque reduce el costo de infraestructura (una sola instancia).
* **Bueno**, porque simplifica el despliegue (el pipeline de CD ejecuta comandos via AWS SSM).
* **Bueno**, porque la comunicación entre servicios (API → Prometheus, Alertmanager → Alert Receiver) ocurre en red interna Docker.
* **Malo**, porque todos los componentes comparten los recursos de CPU y memoria de la instancia, un consumo excesivo de Grafana/Prometheus puede degradar la disponibilidad de la API.
* **Malo**, porque la falla de la instancia afecta simultáneamente a la API y al sistema de observabilidad.
* **Malo**, porque el escalado horizontal de la API en fases futuras necesitará que se refactorice la infraestructura.

### Confirmation

La decisión se confirma revisando el pipeline de CD: el bloque de deploy identifica el host y ejecuta todos los comandos sobre ese único target. El `docker-compose.yml` define los cinco servicios desplegados en el mismo host.

## Pros and Cons of the Options

### Opción A — Única instancia EC2

* **Bueno**, porque minimiza costos de infraestructura.
* **Bueno**, porque simplifica el networking.
* **Bueno**, porque el rollback es atómico (revertir el `docker-compose.yml` revierte todos los servicios simultáneamente).
* **Neutral**, porque el tamaño de la instancia puede ajustarse si los recursos resultan insuficientes, sin cambiar la arquitectura.
* **Malo**, porque no hay aislamiento de fallos entre la API y el stack de monitoreo.

### Opción B — Múltiples instancias EC2

* **Bueno**, porque aísla fallos.
* **Bueno**, porque permite escalar API y monitoreo de independienemente.
* **Malo**, porque incrementa el costo de infraestructura.
* **Malo**, porque complejiza el pipeline de CD al requerir múltiples targets y sincronización de despliegues.