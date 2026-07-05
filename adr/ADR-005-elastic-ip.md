# Asignación de Elastic IP estática a la instancia EC2

## Context and Problem Statement

La instancia EC2 de producción necesita una dirección IP pública estable para que los clientes externos puedan referenciarla y para que el pipeline de CD pueda conectarse a ella. AWS asigna por defecto una IP pública dinámica que cambia en cada reinicio de la instancia.

## Decision Drivers

* La dirección IP de la API debe permanecer estable incluso ante reinicios de la instancia.
* Los clientes externos que referencian la IP del servicio no deben requerir reconfiguración ante cada reinicio de la instancia.
* Costo mínimo: AWS no cobra por una Elastic IP mientras esté asociada a una instancia en ejecución.

## Considered Options

* **Opción A (elegida):** IP Elástica (Elastic IP) estática asignada permanentemente a la instancia EC2.
* **Opción B:** IP pública dinámica asignada por AWS, que cambia en cada inicio de la instancia.

## Decision Outcome

Opción elegida: A, porque garantiza que la dirección IP de la API permanece estable ante reinicios de la instancia, simplifica la configuración de clientes externos y no tiene costo adicional mientras la instancia esté en ejecución.

### Consequences

* **Bueno**, porque la dirección IP permanece estable ante reinicios de la instancia.
* **Bueno**, porque facilita la configuración de clientes externos que referencian la IP del servicio directamente.
* **Neutral**, porque AWS no cobra por una Elastic IP mientras esté asociada a una instancia en ejecución.
* **Malo**, porque si la instancia es terminada sin liberar la Elastic IP, AWS factura la IP no asociada.

### Confirmation

La Elastic IP se verifica en la consola de AWS EC2 $\rightarrow$ Elastic IPs, donde aparece asociada a la instancia `api`. Su estabilidad se confirma reiniciando la instancia y verificando que la IP permanece idéntica. El pipeline de CD referencia la instancia por tag, no por IP, por lo que la Elastic IP beneficia principalmente a los clientes externos.

## Pros and Cons of the Options

### Opción A — Elastic IP estática

* **Bueno**, porque la dirección IP de la API permanece estable incluso ante reinicios de la instancia.
* **Bueno**, porque facilita la configuración de clientes externos que necesitan referenciar la IP del servicio.
* **Neutral**, porque AWS no cobra por la Elastic IP mientras esté asociada a una instancia en ejecución.
* **Malo**, porque si la instancia es terminada sin liberar la IP, AWS cobra por la Elastic IP no asociada.

### Opción B — IP pública dinámica

* **Bueno**, porque no requiere configuración adicional (AWS la asigna automáticamente al iniciar la instancia).
* **Bueno**, porque no hay riesgo de costo por IP no asociada si la instancia es terminada.
* **Malo**, porque la IP cambia en cada reinicio de la instancia, lo que obliga a los clientes externos a reconfigurar la dirección del servicio despues cada reinicio.