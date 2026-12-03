# Hello World Python

API sencilla con un hello world hecho en Python, usando el framework Flask.

## Como instalar los paquetes

Para instalar todos los paquetes del proyecto se usa el siguiente comando:

```pip install -r requirements.txt```

## Como levantar el servicio

Para levantar el API se usa el siguiente comando:

```flask --app main run```

## Despliege en GCP

### Creación y asignación de proyecto

Antes de desplegar el API, es necesario ver los proyectos disponibles:

```gcloud projects list```

Posteriormente, si el proyecto no existe, se puede crear con:

```gcloud projects create <id-project>``` (el id debe ser único globalmente, la misma CLI indica si está repetido)

Luego, se pone dicho proyecto como default:

```gcloud config set project <id-project>```

### Activación de facturación

Un proyecto solo puede funcionar si tiene facturación activa, para esto, se pueden ver las formas posibles con:

```gcloud billing accounts list```

Luego, si el proyecto es nuevo y no tiene facturación, se configura así:

```gcloud billing projects link <id-project> --billing-account=<id-billing>```

### Despliegue del API

Con el fin de que el API esté activa en internet, se levanta mediante:

```gcloud run deploy <id-service> --source .```

### Despliegue con GitHub

Si se desea desplegar usando un repositorio de GitHub, es necesario crear un repositorio y conectarlo mediante la UI de la consola web.