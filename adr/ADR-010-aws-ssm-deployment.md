# Uso de AWS SSM Run Command para ejecutar scripts de despliegue en EC2

## Context and Problem Statement

El pipeline de CD necesita ejecutar scripts de despliegue en la instancia EC2 de producción desde GitHub Actions. Se requiere un mecanismo de acceso remoto que no exponga el puerto SSH (22) a Internet y que se autentique con IAM ya configurados.

## Decision Drivers

* El puerto SSH (22) no debe estar expuesto a Internet en la instancia EC2 de producción.
* La autenticación debe integrarse con IAM, sin necesidad de gestionar claves SSH.

## Considered Options

* **Opción A (elegida):** AWS Systems Manager (SSM) Run Command para enviar el script de despliegue desde el pipeline de GitHub Actions.
* **Opción B:** Acceso SSH directo con una clave privada almacenada como GitHub Secret.

## Decision Outcome

Opción elegida: A, porque elimina la necesidad de exponer el puerto SSH a Internet, delega la autenticación al rol IAM. El agente SSM está instalado en Amazon Linux 2, por lo que no requiere configuración adicional en la instancia.

### Consequences

* **Bueno**, porque no expone el puerto SSH (22) de la instancia EC2 a Internet.
* **Bueno**, porque la autenticación se delega al rol IAM configurado en el pipeline.
* **Neutral**, porque requiere que el agente SSM esté instalado y activo en la instancia EC2 (está incluido por defecto en Amazon Linux 2).
* **Malo**, porque el timeout máximo de SSM Run Command en este pipeline (900 segundos) puede ser insuficiente.

### Confirmation

La implementación se verifica en `.github/workflows/cd.yml`: el job `deploy` usa `aws ssm send-command` con el `DocumentName: "AWS-RunShellScript"` y el `InstanceId` de la instancia `api`. Los logs se verifican con `aws ssm get-command-invocation --command-id $COMMAND_ID --instance-id $INSTANCE_ID`. El Security Group de la instancia EC2 no tiene el puerto 22 expuesto a `0.0.0.0/0`.

## Pros and Cons of the Options

### Opción A — AWS SSM Run Command

* **Bueno**, porque no expone el puerto SSH (22) de la instancia EC2 a Internet.
* **Bueno**, porque la autenticación se delega al rol IAM configurado en el pipeline.
* **Neutral**, porque requiere que el agente SSM esté instalado y activo en la instancia EC2 (está incluido por defecto en Amazon Linux 2).
* **Malo**, porque el timeout máximo de SSM Run Command en este pipeline (900 segundos) puede ser insuficiente.

### Opción B — SSH directo con clave privada

* **Bueno**, porque SSH es un método simple y conocido para acceso remoto a instancias Linux.
* **Malo**, porque requiere almacenar la clave privada SSH como GitHub Secret.
* **Malo**, porque requiere exponer el puerto 22 de la instancia EC2.
* **Malo**, porque si la clave privada es comprometida, es necesario revocarla manualmente, generar una nueva y actualizar el secret en GitHub.