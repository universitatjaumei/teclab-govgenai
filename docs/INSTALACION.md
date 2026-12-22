# Instalación

> **Clase: referencia viva.** Escrita el 2026-09-19. De clonar el repositorio a un sistema que
> responde. Dos caminos —instalar para usar, o montar el entorno para desarrollar—, la elección de
> **modelos locales o por API**, y las trampas que cuestan una tarde si nadie las dice.
>
> Lo que viene después de instalar —crear la organización, el primer asistente, un informe— está
> en [`GUIA_DE_USO.md`](GUIA_DE_USO.md). El despliegue en una VM de GCP, paso a paso, en
> [`DESPLIEGUE_PROTOTIPO_GCP.md`](DESPLIEGUE_PROTOTIPO_GCP.md).

---

## 1. Qué hace falta antes de empezar

Las órdenes son de bash y las mismas en los dos entornos admitidos, **Windows 11** y **WSL2 o
Linux**. Lo único que cambia es cómo se instalan los requisitos:

| | Windows 11 | WSL2 o Linux | Para qué |
|---|---|---|---|
| **Terminal** | **Git Bash**, que trae Git for Windows | La terminal de la distribución | Todas las órdenes de este documento. En Windows, PowerShell no sirve para los guiones `.sh` |
| **Git** | [Git for Windows](https://git-scm.com/download/win), que incluye también bash y `openssl` | El paquete `git` de la distribución | Clonar y generar los `.env` |
| **Docker** con Compose v2 | Docker Desktop | Docker Desktop con la integración de WSL activada para la distribución, o Docker Engine en Linux | La base de datos, el almacenamiento y el sandbox de scripts |
| **[uv](https://docs.astral.sh/uv/)** | Instalador de uv para Windows | Instalador de uv para Linux | Gestiona los paquetes de Python y el propio Python (3.13, el de `server/.python-version`). **No se usa `pip`** |
| **Node 24** | La versión de `.nvmrc` | La versión de `.nvmrc` | El frontend. `frontend/package.json` declara `engines` y `frontend/.npmrc` activa `engine-strict`: con un Node anterior, `npm` falla y dice qué instalar |

**Un único entorno de principio a fin.** En Windows, todo —clonar, instalar, arrancar y probar— se
hace en Git Bash. En WSL, en su terminal y **con el clon dentro del sistema de ficheros de WSL
(`~/`), nunca bajo `/mnt/c`**: un clon en `/mnt/` mezcla los dos entornos (finales de línea,
`node_modules` y `.venv` de otro sistema), es entre 5 y 10 veces más lento y no recarga en
caliente. `scripts/generate_env.sh` lo rechaza con el motivo.

**El Camino A (§2) pide menos**: Docker, Git y bash con `openssl`, más **los puertos 80 y 443
libres**, porque `setup.sh` publica el panel en ellos y se detiene si están ocupados. En un
portátil es habitual que los ocupe otro servidor web. Para saber quién los usa:
`netstat -ano | grep -E ':(80|443) '` en Git Bash, o `ss -ltnp | grep -E ':(80|443) '` en
Linux y WSL.

**No hay proyecto Python en la raíz.** Los proyectos uv son tres —`server/`,
`mcp_server/` y `services/script_sandbox/`— y cada comando se lanza desde su directorio o con
`--project`. Ejecutar `uv sync` en la raíz no instala nada útil.

---

## 2. Camino A — instalar para usar

Es el camino de quien va a levantar la plataforma, no a desarrollarla. Levanta el conjunto
completo en contenedores.

```bash
git clone <repositorio> && cd teclab-govgenai
scripts/generate_env.sh          # genera .env, server/.env y frontend/.env con secretos nuevos
scripts/setup.sh                 # instalación de primera vez
```

**`generate_env.sh`** escribe los tres ficheros de configuración con secretos aleatorios y **nunca
pisa uno que ya exista** salvo con `--force`. Tiene dos modos: `--mode local` (por omisión) deja
todo funcionando sin servicios de pago —Ollama para el modelo y SeaweedFS como almacén S3—, y
`--mode cloud` deja preparadas y comentadas las opciones de Vertex AI y GCS.

**Las credenciales del modelo no las genera nadie: se ponen.** El proveedor del despliegue es
**Vertex AI**, y no usa clave: además de `GOOGLE_CLOUD_PROJECT`, necesita las credenciales por
defecto de la aplicación (ADC) de una identidad con el rol *Vertex AI User* en ese proyecto. **De
dónde salen depende de dónde corre la aplicación**, y la de un sitio no sirve en otro:

- **En una VM de GCP**, de la cuenta de servicio de la máquina. No hay nada que copiar: es lo que
  usa producción, y esas credenciales no salen de la VM.
- **En tu equipo, con la aplicación fuera de Docker** (Camino B), de tu propia cuenta:
  `gcloud auth application-default login`, una sola vez.
- **En tu equipo, con la aplicación en Docker** (este Camino A, fuera de GCP), del mismo login,
  pero **el contenedor no ve el fichero que deja en tu equipo**: `docker-compose.prod.yml` no lo
  monta. Hay que montarlo en `app` con un fichero de compose adicional, que no se versiona:

  ```yaml
  # docker-compose.adc.yml
  services:
    app:
      volumes:
        - ~/.config/gcloud/application_default_credentials.json:/run/adc.json:ro
      environment:
        GOOGLE_APPLICATION_CREDENTIALS: /run/adc.json
  ```

  y levantar con `docker compose -f docker-compose.prod.yml -f docker-compose.adc.yml up -d`.
  En Windows sin WSL, el fichero está en `%APPDATA%\gcloud\`.

El rol lo da quien administra el proyecto. La alternativa es una clave propia de AI Studio
(`GOOGLE_API_KEY`), OpenRouter u OpenAI, que funciona en los tres casos pero no reproduce lo que se
despliega.

**`setup.sh`** hace cinco pasos: comprueba requisitos (Docker, y los puertos **80 y 443**
libres), pide las credenciales del superadministrador, levanta `docker-compose.prod.yml`, aplica
las migraciones y siembra. **Es idempotente de extremo a extremo**: ejecutarlo dos veces no
duplica nada ni rehashea la contraseña que ya pusiste.

**Langfuse va aparte, en el perfil `observabilidad`**: `docker compose -f docker-compose.prod.yml
--profile observabilidad up -d`. Trae con él ClickHouse, Redis y sus dos buckets en el almacén S3, que la
versión 3 necesita y sin los que no arranca, y el *worker* de Langfuse. Sus techos de memoria
suman unos 5,3 GB (ClickHouse y la web 2 GB cada uno, el *worker* 1 GB y Redis 256 MB): son
límites, no consumo medido, pero es lo que hay que poder darle a una máquina que la plataforma no
necesita para funcionar.

**Si tu compose no tiene el servicio `langfuse-worker`, Langfuse no te muestra ninguna traza** (#387). La
versión 3 son dos contenedores: la web recibe las trazas y las encola, y `langfuse-worker` las
lleva a ClickHouse. El compose sólo traía la web. Basta con volver a ejecutar el mismo `up -d` con
el perfil: el *worker* procesa lo que siga en la cola.

**Si actualizas una instalación anterior al 2026-10-28**, tu `.env` no tiene `CLICKHOUSE_PASSWORD`.
La plataforma arranca igual; para el perfil, añádela a mano (`openssl rand -hex 16`). Antes de
esa fecha Langfuse estaba en el compose sin perfil pero no llegaba a arrancar, porque le faltaban
justo esos tres servicios: no se pierde nada que funcionara.

**Si actualizas una instalación anterior al 2026-10-29**, el almacén S3 ya no es MinIO, cuyas
imágenes dejaron de descargarse sin credenciales, sino SeaweedFS (#312). En tu `.env`, cambia
`MINIO_ROOT_USER` por `S3_ACCESS_KEY` y `MINIO_ROOT_PASSWORD` por `S3_SECRET_KEY`, con los mismos
valores o con otros nuevos. El volumen de MinIO no se migra: guardaba los eventos de Langfuse, que
vuelven a llenarse, y la plataforma, salvo que la configuraras con `STORAGE_BACKEND=s3`. Si lo
hiciste, copia antes el bucket con cualquier cliente S3.

**Los secretos de Langfuse sólo se piden al levantar su perfil.** Si tu `.env` no tiene las
siete `LANGFUSE_*` que genera `generate_env.sh`, la plataforma arranca igual. Con el perfil,
`up -d` termina sin error pero Langfuse no llega a servir: sale al empezar y Docker lo reinicia
una y otra vez. `docker compose ps` lo muestra como `Restarting`, y `docker compose logs
langfuse` dice qué variable falta.

Opciones que conviene conocer:

| Opción | Para qué |
|---|---|
| `--dry-run` | Enseña el plan sin tocar nada. Las comprobaciones de requisitos sí se hacen |
| `--non-interactive` | No pregunta: toma `SUPERADMIN_EMAIL`, `SUPERADMIN_PASSWORD` y `SUPERADMIN_NAME` del entorno |
| `--skip-stack` | No levanta Compose; sirve para repetir sólo el sembrado |
| `--skip-checks` | Omite la verificación de Docker y puertos |

Al terminar tienes una organización de ejemplo, un chatbot de ejemplo con sus prompts de
bienvenida en castellano, catalán e inglés, y tu cuenta de superadministrador. El ejemplo sirve
para comprobar que todo responde; **no sirve como punto de partida de nada real**.

---

## 3. Camino B — montar el entorno de desarrollo

Aquí los contenedores son sólo la infraestructura y la aplicación corre en la máquina de quien
desarrolla, que es lo que permite recargar en caliente y depurar. El camino es el mismo en
Windows (Git Bash) y en WSL o Linux: un único bloque de órdenes, que se ejecuta de arriba abajo
desde la raíz del repositorio.

```bash
git clone https://github.com/universitatjaumei/teclab-govgenai.git && cd teclab-govgenai
git switch desarrollo
scripts/generate_env.sh                                   # .env, server/.env y frontend/.env
docker compose up -d --wait postgres                      # espera al healthcheck; el servicio se llama `postgres`, no `db`
scripts/comprobar_entorno.sh contrasena                   # la contraseña del .env es la del volumen
uv sync --locked --project server                         # con modelos locales: añadir --extra local-models (§4)
(cd server && uv run alembic upgrade head)
uv run --project server python server/export_openapi.py   # deja openapi.json también en frontend/
(cd frontend && npm ci && npm run generate:api)           # el cliente de la API no viaja en el repositorio
# comprobar, con Docker encendido y el .env generado
(cd server && uv run pytest tests)
(cd frontend && npm test)
# arrancar, cada servidor en su terminal
uv run --project server uvicorn server.app.main:app --port 8000
(cd frontend && npm run dev)                              # http://localhost:5173
```

**Antes de `pytest` hacen falta el `.env` y Docker encendido.** Sin el `.env`, la suite no sabe a
qué base conectarse; con Docker parado, los tests que usan Postgres fallan o se omiten. Los tests
crean sus propias bases desechables, pero dentro del mismo servidor `postgres`.

**Si `scripts/comprobar_entorno.sh contrasena` avisa de que la contraseña no coincide**, es que el
volumen de Postgres (`ai_agents_hub_postgres_data`) se creó antes con otra: Postgres sólo fija la
contraseña al crear el volumen. El guion explica las dos salidas, con las órdenes escritas, y
**nunca borra el volumen por su cuenta**: borrarlo destruye los datos que contenga.

**El backend se arranca desde la raíz y con `server.app.main:app`.** El paquete importable se
llama `server` y la raíz del repositorio debe estar en el camino de importación. Desde `server/`
falla con `ModuleNotFoundError: No module named 'server'`, un error que no indica que la causa es
el directorio. Es el mismo módulo y el mismo directorio que usa la imagen de producción:
`test_issue92_el_comando_de_arranque_documentado_funciona.py` cruza este comando con el `CMD` del
`Dockerfile`, para que no puedan volver a separarse.

**Qué se ve al arrancar.** `GET http://localhost:8000/` devuelve 404 con
`{"detail":{"code":"NOT_FOUND",…}}`: la aplicación no tiene ninguna ruta en `/`, y no indica un
fallo. La comprobación es `GET /health`, que devuelve `{"status":"healthy"}`. La documentación
interactiva de la API está en `http://localhost:8000/docs`.

**El cliente de la API se genera, no se versiona.** Orval lo deriva de `openapi.json`, que exporta
el backend, y la carpeta donde lo escribe está en `.gitignore` a propósito: es código
generado. Por eso `export_openapi.py` va antes de `npm run generate:api`. Sin ese orden,
`generate:api` falla con `ENOENT … openapi.json` y `npm run dev` con veinte «Cannot find module
`@/shared/api/generated/…`», que no es un problema del frontend sino la arquitectura
*contract-first* indicando que el contrato falta. Los dos pasos se repiten **cada vez que cambie la
API**, y un trabajo de CI se pone rojo si el cliente generado no cuadra con el contrato.

En Windows, `arranque.bat` levanta el backend y el frontend de una vez, pero no genera el
cliente: se hace una vez con las dos órdenes anteriores.

`docker-compose.yml` levanta además `s3`, `clickhouse`, `redis`, `langfuse`, `langfuse-worker` y
`script-sandbox` para quien los necesite; `postgres` es el único imprescindible para arrancar.

---

## 4. La decisión que hay que tomar: modelos locales o por API

La plataforma necesita **embeddings** para buscar en el corpus y, opcionalmente, un **reranker**
para reordenar lo recuperado. Puede hacer las dos cosas de dos maneras, y la elección tiene
consecuencias de tamaño, de coste y de protección de datos:

| | Modelos locales | Por API |
|---|---|---|
| Qué instala | `torch`, `torchvision`, `sentence-transformers` (BGE-M3) | Nada: adaptadores HTTP |
| Dónde se procesa el texto | En tu máquina | En el proveedor |
| Imagen del servidor | **3,11 GB** | **1,84 GB** |
| Arranque | Minutos la primera vez: carga los modelos | Inmediato |

**La diferencia medida es +1,27 GB**, y es el número con el que dimensionar la máquina. Los dos
caminos trabajan a **1024 dimensiones** a propósito, que es el único valor que sirve a la vez a
BGE-M3 en local y a Google en la nube: cambiar de proveedor no obliga a migrar la columna de
vectores ni a reconstruir el índice.

**Cuál elegir.** Si el requisito regulatorio es que el texto no salga de la institución, locales.
Si no, por API sale más barato de operar. El modo *edge* sigue necesitando los locales.

### 4.1 El interruptor (APER.18)

**Por omisión no se instalan.** La imagen hace `uv sync --frozen --no-dev --no-editable`, sin
extras, y hasta APER.18 tener modelos locales exigía **editar el `Dockerfile`**. Ahora es un
argumento de construcción:

```bash
# Construir la imagen del servidor con la pila local
docker build --build-arg EXTRAS_APP="--extra local-models" .

# Con el Compose de producción, sólo el servicio `app` lo lleva
docker compose -f docker-compose.prod.yml build \
  --build-arg EXTRAS_APP="--extra local-models" app
```

En el despliegue automatizado **no se toca el código**: sale de la variable de repositorio
`GOVGENAI_EXTRAS_APP` —vacía significa despliegue estándar; `local-models`, con la pila local—.
La elección es de cada institución, así que vive en su configuración.

**Y la variante va en la etiqueta de la imagen**, que no es cosmético: el despliegue no
reconstruye si la etiqueta ya está publicada, y la etiqueta es el SHA del commit. Sin el sufijo
`-local-models`, activar el interruptor y redesplegar el mismo commit se llevaría la imagen
anterior —la que no lleva modelos— **y sin decir nada**.

En **desarrollo**, el interruptor equivalente es el extra de uv:

```bash
uv sync --locked --project server --extra local-models
```

Sin él, el primer uso de embeddings falla con un mensaje que dice exactamente eso. **Con él, el
primer arranque tarda varios minutos** cargando los modelos: hasta que el servidor no escriba
`Application startup complete`, no responde.

### 4.2 Elegir el proveedor sin reconstruir nada

Cuál se usa **no lo decide la imagen, lo decide la configuración**: una fila de `hub_llm_configs`
con propósito `embedding`. Sin ninguna fila, el local. Misma imagen, distinta fila.

**No hay reserva silenciosa**: si el proveedor configurado no se sabe hablar, el error es
explícito. Degradar a local sin avisar dejaría medio corpus en un espacio vectorial y medio en
otro, y el coseno entre ambos no da error: da respuestas malas. Por la misma razón, cambiar de
modelo de embedding con el corpus ya indexado obliga a reindexar **a propósito**, y un guardarraíl
lo impide mientras no se haga.

---

## 5. Las variables que importan

`.env.example` documenta cada una. Las que hay que mirar sí o sí:

| Variable | Qué decide |
|---|---|
| `DATABASE_URL` · `DATABASE_URL_SYNC` | La base de datos (async y para Alembic). **No hay host ni contraseña en el código** |
| `ENVIRONMENT` | `development` o `production`. En `development` se siembra la cuenta de desarrollo; en producción **no existe** |
| `JWT_SECRET_KEY` | Las sesiones. Cámbiala, y rotarla cierra todas las sesiones abiertas |
| `STORAGE_BACKEND` · `STORAGE_BUCKET` | Dónde van los ficheros: `file`, `s3` (SeaweedFS) o `gcs`. Nunca se escribe con `open()` |
| `DEPLOY_MODE` | `cloud`, `edge` o `all` (por omisión). Decide qué routers se registran |
| `LOCAL_USER_LOGIN_ENABLED` | Contraseña local mientras el SSO institucional no esté conectado |
| `SAML_*` | El SSO, cuando lo haya |
| `SOURCE_URL` | El enlace al código fuente que exige el §13 de la AGPL si has modificado el programa. **Apunta a tu versión** —tu fork, en el commit desplegado—, no al repositorio principal. Lo sirve `GET /api/v1/instancia`, público y sin credencial; vacío significa «sin enlace». Hoy **ninguna interfaz lo enseña todavía** |
| `DEV_ADMIN_EMAIL` · `DEV_ADMIN_PASSWORD` | La cuenta que siembra el arranque en `development`. Sin ponerlas hay valores por omisión que **sólo valen en local** |
| `TRUSTED_PROXY_HOPS` | Cuántos proxies de confianza hay delante. Suponerlo es como se falsifica una IP de origen |
| `AGENTES_EXTENSION_IDS` | Los identificadores de la extensión del navegador de los agentes de unidad a los que se entrega el token de consulta, separados por comas. **Vacía, no se conecta ninguna.** El de la extensión del repositorio es fijo: `extension/README.md` |
| `INDICE_SIN_ACTUALIZAR_DIAS` | Días que puede pasar el guion del índice de un agente sin mandarlo antes de marcarlo como «índice sin actualizar» (3 por omisión). Avisa y no oculta: el agente se sigue ofreciendo. Una hoja subida a mano no caduca |

---

## 6. El esquema lo aplica Alembic, y sólo Alembic

**La aplicación no crea tablas al arrancar.** Si la base no está migrada, la primera consulta
falla con claridad, que es mejor que una tabla aparecida en silencio.

```bash
(cd server && uv run alembic upgrade head)      # aplicar
(cd server && uv run alembic current)           # comprobar en qué revisión estás
(cd server && uv run alembic check)             # los modelos y la cadena de migraciones cuadran
```

En el Compose de producción lo hace el servicio `migrate` antes de que arranque `app`.

---

## 7. Comprobar que ha salido bien

```bash
curl http://localhost:8000/health        # {"status":"healthy"}
```

Y en el navegador: entra en `http://localhost:5173` (desarrollo) o en el puerto 80 (producción),
inicia sesión con la cuenta que creaste, y comprueba que aterrizas en un módulo. Si ves
«sin acceso», el rol está bien pero **falta la concesión de módulo** —§1 de
[`GUIA_DE_USO.md`](GUIA_DE_USO.md)—.

En producción **sólo el panel escucha hacia fuera**. La API (8000), el almacén S3 (9000), Langfuse
(3000) y Ollama (11434) escuchan en `127.0.0.1`: el `curl` de arriba funciona en la propia
máquina, y desde otra se llega con un túnel SSH (`ssh -L 3000:127.0.0.1:3000 …`).

---

## 8. Trampas conocidas

- **El primer arranque con modelos locales tarda minutos.** No está colgado: está cargando BGE-M3.
  Hasta `Application startup complete`, no responde.
- **El servicio de Postgres se llama `postgres`, no `db`.**
- **La suite necesita el `.env` y Docker encendido**, y no depende de la terminal desde la que se
  lance: los tests que ejecutan un guion localizan por su cuenta el bash de Git en Windows, nunca el
  lanzador de WSL de `System32`.
- **Windows se comprueba en CI.** El trabajo `entorno-windows` de `ci.yml` ejecuta en un runner de
  Windows, con Git Bash, la generación de los `.env`, `uv sync --locked`, los tests que lanzan una
  shell y el frontend; no ejecuta la suite con Postgres, que corre en Linux. Un test nuevo que use
  `bash_del_proyecto` debe añadirse a su lista, y `test_issue429_ci_comprueba_windows.py` lo exige.
- **`&&` no existe en Windows PowerShell 5.1.** Se encadena con `;`. PowerShell 7 sí lo admite.
- **El servidor de desarrollo y la suite de tests se pelean por la misma base.** Los tests crean
  bases desechables, pero conviene no tener las dos cosas trabajando a la vez sobre `govgenai`.
- **Si cambias dependencias, el lock va en el mismo commit.** CI instala con `uv sync --locked`, y
  comprobar con `uv sync` a secas no sirve: relockea y siempre pasa. Lo que dice la verdad es
  `uv lock --check`.
- **El puerto 8000 puede quedar ocupado** por un uvicorn anterior que no murió del todo.
- **«Cannot find module `@/shared/api/generated/…`» no se arregla borrando `node_modules`**: falta
  generar el cliente de la API (§3). Es lo primero que hay que descartar ante veinte errores de
  importación en el frontend.

---

## 9. Dónde seguir

| Si quieres | Lee |
|---|---|
| Empezar a usarla | [`GUIA_DE_USO.md`](GUIA_DE_USO.md) |
| Desplegar en una VM de GCP | [`DESPLIEGUE_PROTOTIPO_GCP.md`](DESPLIEGUE_PROTOTIPO_GCP.md) |
| Entender cómo está construida | [`Arquitectura.md`](Arquitectura.md) |
| Saber qué garantiza | [`ESPECIFICACIONES.md`](ESPECIFICACIONES.md) |
| Contribuir | [`../CONTRIBUTING.md`](../CONTRIBUTING.md) |
