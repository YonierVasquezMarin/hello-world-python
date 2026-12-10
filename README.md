# 👋 Hello World Python

API sencilla con un hello world hecho en Python, usando el framework Flask.

## 📦 Como instalar los paquetes

El proyecto usa Python 3.12, el de la carpeta `.venv`. El `python` de `C:\python37` no sirve: `google-adk` pide Python 3.11 o superior.

Para instalar los paquetes con ese entorno:

```
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## ▶️ Como levantar el servicio

Para levantar el API se usa el siguiente comando:

```flask --app main run```

## ☁️ Despliege en GCP

### 🗂️ Creación y asignación de proyecto

Antes de desplegar el API, es necesario ver los proyectos disponibles:

```gcloud projects list```

Posteriormente, si el proyecto no existe, se puede crear con:

```gcloud projects create <id-project>``` (el id debe ser único globalmente, la misma CLI indica si está repetido)

Luego, se pone dicho proyecto como default:

```gcloud config set project <id-project>```

### 💳 Activación de facturación

Un proyecto solo puede funcionar si tiene facturación activa, para esto, se pueden ver las formas posibles con:

```gcloud billing accounts list```

Luego, si el proyecto es nuevo y no tiene facturación, se configura así:

```gcloud billing projects link <id-project> --billing-account=<id-billing>```

### ⌨️ Despliegue con CLI

Con el fin de que el API esté activa en internet, se levanta mediante:

```gcloud run deploy <id-service> --source . --clear-base-image```

Para desplegar cambios nuevos, se suben con:

```gcloud run deploy <id-service> --source . --clear-base-image```

### 🐙 Despliegue con GitHub

Si se desea desplegar usando un repositorio de GitHub, es necesario crear un repositorio y un DockerFile, conectar el repo mediante la UI de la consola web.
Cada vez que se hace push en el repositorio remoto, se lanza un Cloud Trigger, el cual toma los nuevos cambios y los publica en el API.
Si surge un error en GCP al procesar GitHub, se puede re-lanzar Cloud Trigger, con eso sería suficiente.

## 🐶 Datadog

La petición entra a Flask. Al terminar, el mismo proceso envía la traza a Datadog y, si `DD_LOGS_ENABLED` está activo, también los logs. Ese envío usa la API key y el sitio de la cuenta, así que en local se prueba con `flask --app main run` y el `.env`, sin Docker y sin agente.

`main.py` lee `.env` al arrancar. Si hay `DD_API_KEY`, cada respuesta deja una traza y, con `DD_LOGS_ENABLED`, los logs salen por el intake HTTP. Sin esa key el API arranca igual y la telemetría queda apagada.

La API key no está en el repositorio. En local se copia `.env.example` a `.env`. En Cloud Run quedó en Secret Manager:

- Proyecto: `hello-world-python-service`
- Secreto: `datadog-api-key`
- Valor: la API key de Datadog

La cuenta con la que corre Cloud Run, `584114919562-compute@developer.gserviceaccount.com`, tiene el rol Secret Manager Secret Accessor sobre ese secreto. Sin ese rol, la revision no puede leer la key.

En la consola web se cargaron asi: en Secret Manager, **Create secret** con el nombre `datadog-api-key`; en el secreto, **Permissions** y **Grant access** para la cuenta de arriba con el rol Secret Manager Secret Accessor; en Cloud Run, **Edit and deploy new revision**, **Variables and secrets**, las variables de la tabla y **Reference a secret** para exponer `DD_API_KEY` como variable de entorno.

Esas variables quedaron en el servicio `hello-world-python-source-code` (`us-west1`):

| Nombre | Valor |
| --- | --- |
| `DD_SITE` | `datadoghq.com` |
| `DD_SERVICE` | `hello-world-python-source-code` |
| `DD_ENV` | `dev` |
| `DD_SOURCE` | `python` |
| `DD_LOGS_ENABLED` | `true` |
| `DD_LOGS_INJECTION` | `true` |
| `DD_API_KEY` | secreto `datadog-api-key`, version `latest` |

`DD_SITE` tiene que ser el sitio de la cuenta. Con `DD_API_KEY` presente, el proceso activa el envío directo; no hace falta otra variable. El `Dockerfile` arranca Gunicorn sobre `main:app`. Las trazas pueden tardar un segundo en aparecer en APM, bajo el servicio de `DD_SERVICE`.

## 🚩 GrowthBook

Los flags salen de GrowthBook. Al arrancar, y luego cada cinco minutos, el proceso pide el feature `ai-assistant` y guarda el snapshot tipado en memoria. Cada instancia de Cloud Run tiene su propia copia.

El feature `ai-assistant` es JSON. Hoy su valor es:

```json
{
  "theme": {
    "baseColor": "#0057a8"
  }
}
```

La client key no está en el repositorio. En local se puede copiar `.env.example` a `.env`. En Cloud Run se configura como variable de entorno o como secreto, del mismo modo que la API key de Datadog.

| Nombre | Valor |
| --- | --- |
| `GROWTHBOOK_API_HOST` | `https://cdn.growthbook.io`, salvo otro host |
| `GROWTHBOOK_CLIENT_KEY` | client key del SDK |
| `GROWTHBOOK_REFRESH_SECONDS` | `300` |

`GET /api/v1/theme` responde la sección `theme` completa:

```json
{ "baseColor": "#0057a8" }
```

Si todavía no hubo una carga correcta, ese endpoint responde `503`. La ruta `/` no consulta GrowthBook: si falta la client key, el proceso igual levanta.

## 💬 Chat

`POST /api/v1/chat` envía un prompt al agente de Google ADK. El proceso llama a Gemini con la API key de AI Studio. El system prompt sale de Langfuse. Sin `GOOGLE_API_KEY` el API arranca igual y ese endpoint responde `503`.

La clave no está en el repositorio. En local se copia `.env.example` a `.env`.

| Nombre | Valor |
| --- | --- |
| `GOOGLE_GENAI_USE_ENTERPRISE` | `FALSE`, para usar AI Studio y no Vertex |
| `GOOGLE_API_KEY` | API key creada en Google AI Studio |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite`, salvo otro modelo de la capa gratuita |

El primer mensaje puede ir sin sesión:

```json
{ "prompt": "¿Cuál es la moneda de Francia?" }
```

La respuesta trae el id que hay que reutilizar en los turnos siguientes:

```json
{ "reply": "La moneda de Francia es el euro.", "sessionId": "abc123" }
```

La sesión vive en la memoria del proceso. Se pierde al reiniciar. El mismo agente se puede probar aparte, sin pasar por Flask, desde la carpeta `agents`:

```
adk web
```

Esa interfaz queda en `http://localhost:8000` y es solo de desarrollo. Flask sigue en el puerto `8080`. Cada proceso guarda sus propias sesiones.

## 🗒️ Langfuse

El system prompt del asistente es un prompt de tipo text en Langfuse. Se llama `asistente` y se publica con la etiqueta `production`. El código pide esa etiqueta, no un número de versión: un cambio o una vuelta atrás se hacen en Langfuse, sin un deploy nuevo.

Al arrancar el chat, el proceso pide el prompt y el SDK lo guarda cinco minutos. Pasado ese tiempo lo vuelve a pedir en segundo plano. Cada instancia de Cloud Run tiene su propia copia.

Si faltan las claves, si Langfuse no responde o si el prompt no está, el agente usa este texto local:

```
Eres un asistente breve y claro. Respondes en español. Si no sabes algo, lo dices.
```

Las claves no están en el repositorio. En local se copia `.env.example` a `.env`. En Cloud Run se configuran como variable de entorno o como secreto, del mismo modo que la API key de Datadog. `LANGFUSE_BASE_URL` tiene que ser la región del proyecto.

| Nombre | Valor |
| --- | --- |
| `LANGFUSE_PUBLIC_KEY` | clave pública del proyecto |
| `LANGFUSE_SECRET_KEY` | clave secreta del proyecto |
| `LANGFUSE_BASE_URL` | `https://cloud.langfuse.com` en UE, `https://us.cloud.langfuse.com` en EE. UU. |
| `LANGFUSE_PROMPT_NAME` | `asistente` |
| `LANGFUSE_PROMPT_LABEL` | `production`. En local se puede usar `latest` |

