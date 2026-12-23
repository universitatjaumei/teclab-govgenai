# Especificaciones de Gov Gen AI Platform

> **Lo vigila un test.** `server/tests/infra/test_especificaciones_no_miente.py` comprueba que
> todo lo que este documento nombra existe y que los vocabularios que enumera son los que el
> código declara. Si algo de aquí deja de ser verdad, la suite se pone roja. Ver §11.

## 1. Qué es y qué no es este documento

Es la **especificación por capacidad**: para cada cosa que la plataforma sabe hacer, qué garantiza,
dónde se hace cumplir esa garantía, qué la demuestra, y qué queda abierto.

Existe porque faltaba una frase que no está escrita en ningún otro sitio: **«el sistema garantiza
Y»**. Los planes de `planificacion/` dicen «haz X» —son *prompts*, ordenados por ejecución—, y de
ahí no se deduce qué se puede cambiar sin romper nada. Esa deducción es justo lo que necesita quien
llega de fuera a continuar un desarrollo.

**Qué no es, y dónde está en su lugar:**

| No es | Está en |
|---|---|
| Una presentación del proyecto | [`PRESENTACION_PROYECTO.md`](PRESENTACION_PROYECTO.md) |
| El diseño y sus principios | [`Arquitectura.md`](Arquitectura.md) |
| El estado del desarrollo hoy | [`../planificacion/PROJECT_STATE.md`](../planificacion/PROJECT_STATE.md) |
| Por qué algo se hizo así | [`../planificacion/HISTORIAL.md`](../planificacion/HISTORIAL.md) y los docstrings |
| Las reglas de cómo se trabaja | [`../AGENTS.md`](../AGENTS.md), [`../CONTRIBUTING.md`](../CONTRIBUTING.md) |
| El plan de lo que falta | `planificacion/Plan_TDD_Fase1.md` y siguientes |

**Este documento apunta, no copia.** La regla es dura y tiene motivo: el proyecto persigue las
dobles fuentes de verdad —el vocabulario del corpus es dato y no `Enum`, el inventario de
multitenencia lo vigila un test— y un documento que repitiera el estado del desarrollo divergiría
en semanas y mentiría con autoridad. Aquí va lo **estable**: capacidades, contratos, invariantes.
Lo **volátil** —qué bloque está en curso, qué prompt viene— vive en `PROJECT_STATE.md` y aquí sólo
se enlaza.

---

## 2. Cómo leer una capacidad

Cada capacidad de §5 a §7 se describe con el mismo esqueleto:

- **Qué hace** — en una o dos frases, sin jerga.
- **Garantiza** — las afirmaciones que se pueden dar por ciertas al construir encima. Si una es
  falsa, es un defecto, no una decisión.
- **Superficie** — endpoints, tablas y componentes por los que se toca.
- **Invariantes** — lo que no se puede romper, con el sitio donde se hace cumplir.
- **Madurez** — `producción` (desplegado y en uso), `construido` (completo y probado, sin uso
  real todavía), `parcial` (funciona con límites conocidos) o `previsto` (especificado, sin
  construir).
- **Abierto** — lo que falta o está decidido a medias, con el bloque del plan que lo aborda.

**La madurez es deliberadamente gruesa.** El detalle fino (qué prompt, qué fecha) está en
`PROJECT_STATE.md`, que es lo que se actualiza a diario; si se repitiera aquí, este documento sería
viejo la semana que viene.

---

## 3. El sistema en una página

Gov Gen AI Platform da a una administración pública cuatro cosas sobre una misma base:

1. **Asistentes informativos** que responden sobre su normativa **citando la norma**, y que
   **callan** cuando no tienen fundamento.
2. **Curación de contenido**: rastrear su portal, revisar qué ha cambiado y decidir qué entra al
   corpus.
3. **Informes y automatización**: plantillas con datos deterministas y valoración de la IA sujeta
   a aprobación humana.
4. **Administración multiorganización**: una instalación sirve a varias organizaciones sin que se
   vean entre ellas.

```
┌─ frontend/src ────────────────────────────────────────────────┐
│  admin · curation · redaccion · widget                        │
└───────────────────────┬───────────────────────────────────────┘
                        │  contrato OpenAPI → cliente generado (Orval)
┌───────────────────────┴───────────────────────────────────────┐
│  server/app/routers · api/v1        registrados en main.py     │
├───────────────────────────────────────────────────────────────┤
│  server/app/modules/                                          │
│    agents_hub   asistentes, corpus, ingesta, evaluación       │
│    curation     rastreo de portales y revisión                │
│    redaccion    informes, plantillas, scripts, sandbox        │
│    automation   flujos, ETL, PDF                              │
├───────────────────────────────────────────────────────────────┤
│  server/app/core/    auth · tenancy · ámbito · storage ·      │
│                      llm gateway · language_mode · llm_text   │
├───────────────────────────────────────────────────────────────┤
│  PostgreSQL 16 + pgvector   ·   almacenamiento vía fsspec     │
└───────────────────────────────────────────────────────────────┘
```

**Dos fronteras estructurales** que condicionan cualquier código nuevo, y que están explicadas en
`AGENTS.md`:

- **Cloud / Edge.** La configuración administrativa vive en el cloud; los datos del cliente
  —conversaciones, documentos, expedientes— pueden vivir en un *edge node* dentro de su nube. Dos
  `DeclarativeBase` separadas (`HubConfigBase`, `HubOperationalBase`), sin `relationship()` que
  las cruce, y `ConfigProvider` como único camino del edge a la configuración.
- **Organización.** Toda tabla de configuración declara su ámbito en `__ambito__`, y hay
  **cuatro** posibles: `plataforma`, `organizacion`, `heredable` (nulo = plataforma, y se hereda)
  y `derivada` (la organización se alcanza por otra tabla). Son cuatro y no tres porque tres
  serían una mentira. El inventario tabla por tabla está en
  [`MULTITENENCIA.md`](MULTITENENCIA.md), y lo vigila su propio test.

---

## 4. Invariantes de plataforma

Lo que no se puede romper. Cada uno dice **dónde se hace cumplir**, porque un invariante que sólo
vive en un documento no es un invariante: es una intención.

| # | Invariante | Se hace cumplir en |
|---|---|---|
| I1 | **Una respuesta sin cita válida no se entrega.** Si no hay fundamento en el corpus recuperado, el asistente se rinde con el mensaje del chatbot | `agent/citation_validator.py` (`enforce_citation_contract`) |
| I2 | **Sólo se cita lo que se recuperó.** Un ancla que el modelo no tuvo delante se degrada al documento; lo que apunta fuera del conjunto pierde el enlace, no la mención. Se admiten las anclas de un documento entregado entero, si se cita en nuestro sitio (#336). **La corrección sólo llega a la pantalla con `show_citation_corrections`** (#337): sin él, el contrato decide si la respuesta se entrega, pero lo que se ve son los tokens tal como salieron | `degradar_anclas` + `despojar_remisiones`, en ese orden; `turno_de_chat` para lo que se ve |
| I3 | **La taxonomía nunca entra en el texto que se embebe.** En `embedding_text` sólo va contexto estructural. Reclasificar tiene que costar un `UPDATE`, no un reindexado | contrato del corpus + guardarraíles de ingesta |
| I4 | **El vocabulario es dato, no código.** Ámbitos, submaterias, módulos y categorías de datos viven en tabla versionada; prohibido `Enum` de Python o `CheckConstraint` para ellos. Los **ejes** sí son estructura y van en `StrEnum`: añadir uno exige código que lo consuma | `core/auth/modulos.py`, `vocabulary_service.py`, vocabulario del corpus |
| I5 | **Quien no gestiona una organización no ve sus datos.** Y una lista de organizaciones vacía significa «ninguna», no «todas» | `core/auth/tenancy.py`; `test_tenant_isolation.py` |
| I6 | **El frontend no calcula permisos.** El servidor manda `acciones_permitidas` o banderas por fila; React itera | reglas maestras de `AGENTS.md`; DTOs de cada router |
| I7 | **El frontend no define tipos de datos a mano.** Todo sale del contrato OpenAPI vía Orval | job `API Contract` de CI |
| I8 | **Ningún router sirve datos sin acotar por tenencia, o declara por qué no.** | `test_router_inventory_is_walked.py` |
| I9 | **Un docstring no autoriza nada.** Declarar un módulo obliga a exigirlo con `require_module` | el mismo test |
| I10 | **El contenido del modelo se lee con `texto_de`.** Gemini devuelve `content` como lista de bloques en cuanto hay más de una parte, y quien asume `str` falla más tarde y en otro sitio | `core/llm_text.py` + guardarraíl de USR.8 |
| I11 | **Los ficheros de negocio se guardan por `StorageService`**, nunca con `open()`: el contenedor es efímero y el proveedor, cambiable | `core/storage.py`; regla de portabilidad |
| I12 | **La organización fija el suelo de anonimización y el informe sólo puede endurecerlo, nunca relajarlo**; y el `model_factory` no anonimiza: recibe los datos como se los entreguen. La anonimización previa al LLM es una capacidad **que se elige**, porque depende del contrato con el proveedor y del tipo de datos, y ninguna de las dos cosas es una decisión de quien redacta un informe. Pedir un modo más flojo que el de la organización no es un 4xx: se aplica el suelo y se devuelve el motivo. **El suelo se resuelve al ejecutar el informe**, no en el momento en que alguien tocó la pantalla: si sólo se aplicara al guardar, endurecer la política de la casa hoy no alcanzaría a los informes de ayer, que seguirían corriendo con lo que tuvieran guardado | `redaccion/services/anonymization/politica.py` (`modo_efectivo`, `modo_de_ejecucion`); `anonymization_router` y `drafting_runner` |
| I13 | **Código que no ha pasado el filtro no se ejecuta.** Auditoría AST sin hallazgos críticos + prueba en sandbox + declaración responsable, **y el filtro es automático**: la aprobación humana previa dejó de ser la puerta en FUN.3/FUN.4, porque la Instrucció 02/2026 la prohíbe como condición para compartir dentro del servicio. La persona entra **después**, en la revisión posterior, que puede pedir correcciones, reclasificar o suspender. La única aprobación previa que queda es el paso a nivel 3 | `redaccion/services/script_auditor.py`, `redaccion/funciones_service.py`, `redaccion/funciones_acciones.py`, `SANDBOX_SECURITY.md`, `CATALOGO_FUNCIONES.md` |
| I14 | **El esquema lo define Alembic, y sólo Alembic.** La aplicación no crea tablas al arrancar; un modelo cambiado sin su migración es un fallo de CI, no una tabla aparecida | `alembic check` en CI tras `upgrade head`; `test_bd2_alembic_es_la_unica_fuente.py` |
| I15 | **El servidor sólo pide URL de la red pública, y lo comprueba en cada salto.** Una dirección privada, de *loopback* o de enlace local —el servidor de metadatos de la nube, los contenedores vecinos— no se pide, ni directamente ni **llegando a ella por una redirección**. La forma de la URL la validan los contratos de entrada (422 con motivo); el destino resuelto, cada petición. Hay una válvula de desarrollo, `CRAWLER_ALLOW_PRIVATE_TARGETS`, y **producción se niega a arrancar con ella puesta** | `core/red_publica.py` + `cliente_de_rastreo` en `modules/curation/spider.py`; los cuatro gates de `core/config.py`; `test_aper1_*` |
| I16 | **Lo que corre dentro del servidor registra, no imprime.** Un `print()` en producción sale sin nivel, sin marca de tiempo y sin nombre de módulo: no se puede filtrar por severidad ni subir el detalle de un servicio sin subirlo de todos. Una herramienta de consola **sí** imprime —le habla a quien la acaba de ejecutar— y se distingue por serlo (`typer.Typer()`, `__main__`, `argparse`), no por declararlo | `configurar_logging` en `main.py` (nivel por `LOG_LEVEL`); `test_issue18_lo_que_corre_en_el_servidor_no_imprime.py` |
| I17 | **La contraseña que pone otra persona vale una sola vez.** Restablecerla deja la cuenta marcada, y mientras la marca siga puesta el token que se emite **no sirve para nada más que cambiarla**: el resto de la API responde 403. Se hace cumplir en el servidor y no en el panel, porque un aviso en pantalla dejaría la contraseña viva para quien llame a la API a mano. Y queda dicho quién restableció y cuándo: sin la traza, un restablecimiento es indistinguible de un cambio propio | `api/deps.py` (`_exigir_el_cambio_pendiente`); `hub_users_router.set_usuario_password`; `test_issue94_la_contrasena_restablecida_es_de_un_solo_uso.py` |
| I18 | **Una organización con datos no se borra; se desactiva.** Borrarla en cascada sería irreversible y alcanzaría ficheros del almacenamiento, así que mientras le queden sitios, informes, plantillas, funciones o sus artefactos, agentes de unidad o pares léxicos, el borrado es un 409 que dice qué le queda. La traza —registro de actividad, manifiestos, interacciones— no lo impide y sobrevive. Lo que sí cascadea, sus chatbots, se lleva su corpus y sus trabajos de ingesta en la misma transacción —y sus `.md` fuente después del commit—, porque nada de eso cuelga de ellos por clave foránea; es el mismo camino que borrar un chatbot | `datos_del_cliente_local.py` (`LO_QUE_BLOQUEA_EL_BORRADO`, tras el puerto `DatosDelCliente` desde #298), `hub_organizaciones_router.py` (`delete_organizacion`); `test_issue252_borrar_una_organizacion_purga_su_corpus.py` |
| I19 | **Todo error de la API sale como `{"detail": {"code", "message", …}}`**, salvo la validación de entrada, que conserva la forma estándar de FastAPI. Y **ningún error lleva al cliente el texto de una excepción que no se previó**: un fallo sin capturar responde 500 con un mensaje fijo y el detalle va al registro. Decisión del 2026-10-25 (#276), aunque cambió lo que recibía quien leía `detail` como texto | `core/errores.py` (manejador central y esquema `ErrorDeLaApi` en el contrato); `test_issue276_los_errores_tienen_un_solo_formato.py` |

**Cómo se usa esta tabla.** Al escribir código nuevo, si tocas algo que aparece en la columna
derecha, el test correspondiente es el que te dirá si te has pasado. Si crees que un invariante
debe cambiar, es una decisión de arquitectura: va con su documento en `docs/`, no con un *commit*.

---

## 5. Capacidades — Fase 1

### 5.1 Asistentes informativos

**Qué hace.** Responde preguntas sobre la normativa de una organización citando el artículo, y
declina cuando no tiene con qué responder.

**Garantiza.**
- Toda afirmación entregada lleva cita a un documento **efectivamente recuperado** (I1, I2).
- La respuesta no presenta como vigente lo que no lo está; la preferencia de lengua opera
  **dentro** de la misma vigencia, nunca por encima. Si cita una norma cuya vigencia no ha
  confirmado una persona, **lo dice al final**, nombrándola (VIS.3). Hasta #337 el aviso se
  calculaba y no llegaba a la pantalla. Un documento sin `estat_vigencia` —subido, rastreado— no
  es una norma y no lo lleva.
- El flujo termina siempre: o `done` con `interaction_id`, o `error`. Nunca silencio.
- Cada turno queda registrado con su consumo, y es valorable por `interaction_id`.
- **El modelo sabe qué día es y en qué curso académico** (septiembre a agosto, en la hora de
  Madrid). Sin eso trataba como futuros plazos ya pasados (#364). La línea va al final del
  contexto, detrás de los documentos, para no invalidar cada día el prefijo que se sirve desde
  caché.

**Superficie.** `POST /api/v1/hub/chat/{chatbot_id}` (SSE: `status`, `token`, `discard`, `done`,
`error`) · `hub_feedback_router` · `HubChatbot`, `HubInteraction`, `HubDocumentChunk`.

**Cómo está construido.** Un `CoreGraph` de LangGraph con cuatro estrategias enchufables por eje:
recuperación, fusión, plantilla y **política de lengua**. Tres modos de recuperación en uso: `RAG`
(híbrido vectorial + texto completo, con desempate determinista), `MD_AGENT_SELECTOR` (el modelo
lee documentos enteros con *tools*) y `MD_LONG_CONTEXT` (el corpus entero en el contexto, para
corpus pequeños; cita la página y el apartado, y sus fuentes son lo que cita, #334–#336).

**Invariantes.** I1, I2, I10.

**Madurez**: `producción` — cuatro asistentes sirviendo en el piloto.

**Abierto.**
- **Declinar es el hueco medido**, no recuperar: 21 de 21 escenarios bien anotados recuperan la
  norma correcta, y el umbral de calidad no arregla la abstención. Bloque **RHR** (revisión humana
  de respuestas) es el camino elegido.
- La comprobación de fundamento está **apagada por medición**: rechazaba 10 de 30 respuestas
  buenas. Reactivarla exige otro mecanismo, no otro número.
- **Las correcciones de citas no se ven por omisión** (#337): mostrarlas reemplaza el texto al
  final de la respuesta, y se enciende por chatbot (`show_citation_corrections`) midiendo cada
  asistente. Medido sobre 25 preguntas: 7 de 73 enlaces del vectorial y 17 de 77 del contexto
  largo se habrían corregido.
- Perfiles `router` y `aggregator` declarados y **sin implementar**: sus factorías lanzan
  `NotImplementedError` a propósito, para no construir un grafo que recuperaría vacío en silencio.

---

### 5.2 Política de lengua

**Qué hace.** Decide en qué lengua responde un asistente y qué versión de una norma bilingüe
prefiere.

**Garantiza.** Tres modos y sólo tres, configurables en cascada y validados al escribirse:

| Modo | Qué hace |
|---|---|
| `prefer` | Responde en la lengua de la pregunta —castellano, valenciano o inglés— y prefiere esa versión. **Es el defecto** |
| `none` | Sin política: ni detección, ni orden por lengua, ni instrucción en el prompt |
| `fixed:<código>` | Responde siempre en esa lengua, pregunten como pregunten |

- **En `prefer`, la lengua de la respuesta la decide el modelo, no un detector** (#363). El
  prompt le pide la de la pregunta entre castellano, valenciano e inglés y, si no está clara, la
  de la página donde está el widget (`lang` de la petición). `langdetect` sólo elige qué versión
  del corpus se prefiere: acotado a esas tres lenguas, con semilla fija y, por debajo de 0,8 de
  confianza, la de la página. Antes decía «Responde en pt» a «¿Cuál es mi nota de DOCENTIA?» y
  cargaba el corpus en las dos lenguas.
- Un valor que no sea uno de los tres da **422 con los modos enumerados**. Antes era texto libre y
  un typo caía a `prefer` sin avisar a nadie.
- El panel **no escribe la lista**: la pide a `GET /api/v1/hub/opciones/lengua`.
- Los códigos que ofrece el catálogo son los **del corpus** (`val`, no `ca`), y **`ca` y `val` son
  la misma lengua en todo el sistema**: se traduce a `val` en las cuatro puertas por las que entra
  una lengua —la detección de la pregunta, el `language:` del front-matter de un `.md`, el
  `idioma` del manifiesto de un paquete de corpus y el `fixed:<código>` de la API—. Antes sólo se
  traducía en la detección, así que un `fixed:ca` pasaba la validación de forma y daba una
  preferencia que no prefiere ninguna versión de ninguna norma, en silencio, y un documento
  ingerido como `ca` quedaba con un código que no usaba nadie más.

Y dos garantías más, que son las que deciden qué lee quien pregunta:

- **La preferencia de lengua opera DENTRO de la misma vigencia, no por encima de ella** (VIS.4).
  Entre dos versiones de una norma manda primero la vigencia y después la lengua: si la versión
  confirmada por una persona sólo está en la otra lengua, se cita ésa y se advierte de la lengua;
  nunca al revés. Citar en la lengua correcta algo que nadie ha confirmado que rija es un error de
  fondo; citar lo confirmado en otra lengua es una incomodidad, y encima se avisa. `fixed:` no
  entra en esto: filtra a una lengua por definición y ahí la vigencia no compite con nada.
- **Si la norma citada está en otra lengua que la respuesta, se dice — en la lengua de la
  respuesta y en las dos direcciones** (VIS.5). Desde #363 la lengua de la respuesta la elige el
  modelo, así que el aviso se decide **después de generar**, con la lengua detectada sobre la
  propia respuesta (sin los títulos de los enlaces, que están en la de la fuente), y no con la
  preferida para el corpus (revisión de la PR #365). El aviso sale de la lengua de la **fuente**, no de la de la pregunta:
  quien escribe en valencià ya sabe en qué lengua escribe, y lo que necesita saber es que el
  enlace le lleva a un documento en castellano. Preguntar en castellano y recibir una norma en
  valencià es el caso mayoritario del corpus real —232 de 334 documentos del asistente normativo
  están en `val`— y antes era justo el que no avisaba.
- **Y el aviso dice qué se está leyendo, no sólo adónde lleva el enlace.** Al corpus sólo entran
  originales: no se sube ni una traducción. Así que cuando la norma citada está en la otra lengua,
  lo que lee quien pregunta es una traducción que **el modelo acaba de hacer, que nadie ha
  revisado y que no está publicada en ningún sitio**, y el aviso lo dice con esas palabras. Va en
  el aviso condicional y no en el permanente de contenido generado por IA —que ya advierte de que
  las respuestas no han pasado revisión lingüística— porque sale sólo cuando es verdad: en una
  norma que sólo existe en valencià, preguntada en valencià, no hay traducción ninguna, y un aviso
  que sale siempre se aprende a ignorar.

**Superficie.** `core/language_mode.py` · `hub_opciones_router` · `HubOrganizacion.default_language_mode`
· `HubChatbot.language_mode` · `PreferLanguagePolicy` en `strategies/protocols.py` (el orden) ·
`_build_translation_warning` en `api/v1/hub_chat.py` (el aviso) ·
`agents_hub/services/language_detector.py` (el único punto que produce la lengua de una pregunta) ·
`core/lengua_del_corpus.py` (el único sitio donde está escrito que `ca` y `val` son la misma
lengua, compartido por la detección, los modos, la ingesta y el manifiesto del corpus).

**Madurez**: `producción` — desplegado el 2026-09-07 (bloque LANG, 2026-09-03). El orden por
vigencia y el aviso de lengua entraron antes, el 2026-08-25 (VIS.4 y VIS.5), y llevan en `main`
desde entonces; lo que faltaba no era el despliegue, era escribir aquí qué garantizan.

**Abierto.** Ningún despliegue monolingüe real lo ha usado todavía; el juicio sobre si el
castellano de una respuesta fijada suena institucional o a traducción automática está pendiente de
una persona (`pruebas_manuales/pruebas_manuales_bloqueLANG.bat`).

Y el orden por vigencia **todavía no decide nada en el corpus de hoy**, porque casi ninguna norma
tiene sus dos versiones emparejadas: 47 traducciones no declaran de qué norma son versión
(`versio_idiomatica_de` nulo). La regla está escrita antes de que el corpus la necesite, a
propósito — cuando lleguen los emparejamientos, nadie va a estar mirando esta parte del código.

---

### 5.3 Corpus normativo y su ciclo de vida

**Qué hace.** Mantiene el cuerpo normativo que citan los asistentes: qué entra, en qué lengua, con
qué clasificación y hasta cuándo vale.

**Garantiza.**
- Al corpus **sólo entra `.md`** conforme a [`CONTRATO_MD_CORPUS.md`](CONTRATO_MD_CORPUS.md). La
  conversión ocurre **fuera** de la aplicación; el servidor no lleva conversor de documentos.
- Clasificación por **ámbito** y **submaterias** desde vocabulario en tabla, con `vigent` y
  `substituit_per_codi` para renombrar y fusionar sin reindexar (I3, I4).
- **Renombrar o fusionar un término reclasifica los documentos que lo usaban**, en una sola
  operación (`--substituir … --per …` del cargador de vocabulario). Las dos mitades no se pueden
  invocar por separado a propósito: marcar el término sin barrer los documentos no da ningún
  error y deja la búsqueda por el código nuevo sin encontrarlos.
- **Una versión por norma y lengua**; `ca` ≡ `val`; la vigencia se expresa con un eje, y la
  validación y la caducidad se comparten entre versiones.
- Reingesta **idempotente**: volver a ingerir lo mismo no duplica ni reembebe.
- Recuperación en **tres niveles** (fragmento, documento, índice), ya implementada.

**Superficie.** `agents_hub/ingestion/` · `agents_hub/services/retrieval/` · `HubDocument`, `HubDocumentChunk`
· `ingestion_router`, `hub_tasks_router`.

**Invariantes.** I3, I4.

**Madurez**: `producción` — corpus real de normativa propia ingerido en los cuatro asistentes.

**Abierto.**
- **Catálogo de procedimientos** (bloque **PRC**): el piloto no contesta plazos, silencio ni canal
  porque eso no está en la normativa. Bloqueado por dos prerrequisitos externos —fichas validadas
  por los servicios y una consulta de descarga que debe habilitar el equipo del catálogo—.
- El vocabulario **está pendiente de validación por Secretaría General**: va a cambiar, y por eso
  I3 y I4 no son negociables.

---

### 5.4 Curación de portales

**Qué hace.** Rastrea un portal institucional real, detecta qué ha cambiado y presenta hallazgos
para que una persona decida qué entra al corpus.

**Garantiza.**
- Rastreo con cadencia, alta automática de páginas nuevas y reingesta de las cambiadas.
- Los hallazgos se revisan **uno a uno**; nada entra al corpus sin decisión humana. **Lo que una
  persona revisó no se pierde**: el estado es del hallazgo, lo ven igual todos los de la
  organización, y un nuevo rastreo o análisis lo vuelve a detectar sin tocar el estado; la
  reconciliación sólo cierra lo `new` o `confirmed` que ya no se detecta, nunca lo descartado.
  Comprobado de punta a punta el 2026-10-08.
- **Quien cura propone qué páginas deberían alimentar un asistente** (2026-10-08): una marca por
  página, con quién y cuándo, independiente de cualquier asistente y que un nuevo rastreo no
  borra. Proponer sólo pide el módulo `curacion`; publicar sigue pidiendo además `chatbots`, y
  Publicación filtra por lo propuesto. **Se puede proponer mientras se rastrea el sitio** (#247):
  el rastreo confirma cada página al guardarla en vez de bloquearlas todas hasta el final.
  **Una página de navegación no se propone** (#345): si su texto son enlaces —lo mide el
  rastreo, separando las líneas que son enlace del texto propio—, la auditoría la clasifica
  aparte de las escasas y el servidor rechaza proponerla o ingerirla a mano desde Publicació,
  salvo que quien cura descarte el hallazgo. Tampoco entra sola al corpus: es un tipo bloqueante.
- Salvaguardas contra el vaciado: una pasada parcial no puede dar de baja el resto del portal.
- **Un rastreo a la vez por sitio, y el que corta un reinicio no es silencioso** (#360). El sitio
  dice en el contrato si se está rastreando y desde cuándo; un segundo —a mano, por «Analizar» o
  del planificador— recibe 409 o se deja para la pasada siguiente, y el planificador recorre en
  serie las secciones de un mismo portal. Lo que un despliegue o una caída deja a medias se da por
  interrumpido al arrancar y queda en el diario; una marca de más de 24 h no bloquea.
- **El rastreo no sale de la red pública** (I15). Quien da de alta un sitio decide a dónde pide
  el servidor, y basta tener el módulo de curación (antes, ser administrador): hasta APER.1 eso alcanzaba la red
  interna del despliegue y el texto volvía en el informe de reconocimiento. Ahora la dirección se
  comprueba en **cada petición y cada redirección**, y una raíz privada se rechaza al darla de
  alta con un 422 que dice por qué.

**Superficie.** `modules/curation/` (`site_crawler.py`) · `curation_router` · pantallas
`/curation/*` · `core/red_publica.py` y `cliente_de_rastreo`, el único sitio del módulo donde se
construye un cliente HTTP.

**Madurez**: `producción` — el portal real de la UJI, con sus trampas inventariadas (conmutador de
idioma, http+https duplicados, la misma sección bajo dos prefijos, archivo por curso académico).

**Y encima de esto**, §5.11 añade el apartado que se mantiene solo: la misma curación, acotada a
una sección del portal y con el ciclo de vida cerrado.

---

### 5.5 Informes, scripts y ejecución determinista

**Qué hace.** Compone informes con tablas deterministas por plantilla y valoración de la IA sujeta
a aprobación o edición humana.

**Garantiza.**
- **Las tablas las calcula código, no el modelo.** La IA valora; no inventa cifras.
- **Un apartado no se redacta sin los datos de los que declara depender.** Si el bloque del que
  depende falló, se marca fallido en cascada y no se llama al modelo: una valoración escrita sin
  sus datos parece fundamentada y no lo está. Y lo transitorio se reintenta —un *timeout* no deja
  el apartado caído para siempre—, con la cuenta de intentos en el estado del bloque.
- Ningún script se ejecuta sin **auditoría AST + sandbox + aprobación** (I13).
- **Quien propone un script puede también aprobarlo** (decisión del 2026-10-22). No hay
  separación entre proponente y revisor, y es a propósito: con un solo superadministrador, o un
  solo administrador por organización, exigirla bloquearía el flujo. Lo que sí se exige es que
  quien aprueba pueda revisar la propuesta —de su organización, o superadministrador para las que
  no tienen— y tenga poder sobre la plantilla de destino.
- **Una ejecución del sandbox no ve otra** (2026-10-22): se ejecutan de una en una y al acabar se
  mata todo lo que el guion lanzó, así que mientras corre un guion no existen los ficheros de otra
  organización. La auditoría por nombres no es la frontera —se saltaba con `sys.modules`—, y por
  eso esta garantía no depende de ella. Lo abierto está en `SANDBOX_SECURITY.md` §3.
- El formulario de un script se pinta desde un `ui_contract` que manda el servidor: el frontend no
  conoce los campos a priori (I6).
- Toda ejecución deja `RunManifest`: qué se ejecutó, con qué versión y con qué datos.
- **Elegir un modo de anonimización cambia lo que ve el modelo**, y el manifiesto registra
  cuántos datos se trataron por tipo —sin originales ni sintéticos— y **si la detección de
  nombres en texto libre estuvo disponible**. Lo segundo importa tanto como lo primero: sin
  modelo lingüístico la anonimización sigue cogiendo identificadores estructurados y deja pasar
  los nombres dentro de la prosa, y el resumen saldría igual de saludable. Una capacidad que se
  elige tiene que poder distinguirse de una capacidad que no está (I12).
- **Los datos de prueba anonimizados de un script se pueden comprobar.** La anonimización deja en
  la propuesta un informe sin valores —qué columnas o fragmentos se sustituyeron, qué se mantuvo
  aunque pareciera personal y cuántos valores originales siguen en el resultado—; lo ven quien
  propone y quien revisa, junto con el sintético, que se puede bajar. Si quedó algo personal, la
  revisión para plantilla global exige aceptarlo y queda quién y cuándo. Ni el mapa ficticio→real
  ni lo subido sobreviven a la propuesta (#251, #255).

**Superficie.** `modules/redaccion/` · `redaccion_*_router` (plantillas, workspaces, scripts,
gráficos, manifiestos) · [`REDACCION_CONTRACT_FIRST.md`](REDACCION_CONTRACT_FIRST.md).

**Invariantes.** I13, I6.

**Madurez**: `construido` — utilizable de punta a punta; el caso guía es el informe de seguimiento.

**Cerrado por el bloque FUN**, y merece recordarse porque explica §5.12: hasta entonces el código
aprobado **se incrustaba copiado** en cada plantilla, así que dos plantillas con la misma
extracción eran dos copias y dos aprobaciones, y un error se arreglaba N veces. Hoy se referencia
por `funcion_id@versión`.

---

### 5.6 Identidad, roles y multitenencia

**Qué hace.** Dice quién es cada quien, qué puede hacer y a qué organización pertenece.

**Garantiza.**
- Cuatro roles: `superadmin` (plataforma), `admin` (una organización), `informer` (valida
  respuestas), `user`.
- **La identidad de administración es `HubUser` con `role='admin'`**, con lo que varias personas
  pueden administrar la misma organización. `AdminAccount` se queda con el partner y la
  facturación. Decisión escrita en [`DECISION_IDENTIDAD_DE_ADMINISTRACION.md`](DECISION_IDENTIDAD_DE_ADMINISTRACION.md).
- **Acceso por módulos concedidos, no por roles nuevos**: `chatbots`, `curacion`, `informes`,
  `automatizacion`, `personas`, `registro`, `utilidades`, `agentes`, `consulta_agentes`, `plataforma`.
  `automatizacion` es el catálogo de funciones, que salió de `informes` el 2026-10-05: una función
  externa no produce ningún informe; los scripts que quien redacta propone para su plantilla siguen
  en `informes`. El catálogo es tabla (I4). El superadmin no
  necesita concesión, y **un módulo marcado `de_oficio` en el catálogo tampoco**: lo tiene
  cualquier persona de la plataforma, también quien se dé de alta mañana, y concederlo se rechaza
  porque no cambiaría nada. Hoy lo son `utilidades` y `consulta_agentes`. Los de una persona se
  editan **de una vez** desde su fila en Personas: se manda la lista entera y el servidor
  reconcilia en una transacción, sin tocar lo que la pantalla no ofrece (2026-10-07).
- **Curar pide el módulo `curacion`, no un rol** (2026-10-07): con rol `user` se cura. Pedía `admin`
  y no comprobaba el módulo, así que para dejar curar había que hacer administrador. Lo que toca el
  corpus de un chatbot —elegir, ingerir y retirar páginas, huecos y caducidades— pide además
  `chatbots`.
- **Un administrador fija la contraseña sólo de usuarios e informadores** de su organización
  (2026-10-07). Antes, de cualquiera de ella, y como el login institucional mete en la organización
  también al superadministrador, eso era escalar a superadministrador.
- Toda consulta que sirva datos de inquilino se acota con `scope_query_to_orgs`, y **la lista vacía
  significa «ninguna»** (I5, I8).
- Contraseña local para personas, con interruptor `LOCAL_USER_LOGIN_ENABLED` para apagarla cuando
  llegue el SSO. Cualquiera puede cambiar la suya, exigiendo siempre la actual.
- **Un token personal (PAT) sólo entra donde el endpoint declara qué alcance acepta** (#214,
  2026-10-06). Lo hace cumplir `get_current_user`: si la ruta no declara alcance
  (`require_scopes`, `require_pat_scopes`) o es de persona (`require_sesion_humana`), el token
  recibe 403 `PAT_NO_PERMITIDO`, **sea cual sea el rol de su dueño**. Antes, un endpoint que no
  decía nada aceptaba cualquier token, y un token de superadministrador emitido sólo para anotar
  usos podía conceder módulos. Un endpoint nuevo que no declare nada es de sesión, no de máquina.
- **Un PAT vale lo que vale hoy su dueño** (2026-10-22). `PatService.verify` comprueba en cada
  petición que la persona existe, está activa y **conserva el rol con el que lo emitió**: los
  alcances se validaron contra el techo de ese rol, así que con otro no se reinterpretan. Antes el
  principal salía del rol guardado en la fila, y desactivar, borrar o rebajar a alguien no tocaba
  sus tokens. **Un PAT caduca siempre**: a los 90 días si no se dice, y nunca más allá de un año.
  Un superadministrador revoca el de cualquiera.
- **La sesión de navegador no se revoca**: el JWT vale hasta que caduca (`JWT_EXPIRATION_MINUTES`,
  60 en producción) y lleva dentro el rol y las organizaciones. Desactivar a una persona corta sus
  PAT en la siguiente petición, pero **su sesión abierta dura hasta esa caducidad**. Es una
  decisión: comprobar la persona en cada petición de sesión costaría una consulta por petición.
- **Un PAT se puede acotar a una organización al emitirlo** (#230), y **acota, nunca amplía**:
  quien no es superadmin sólo elige una de las suyas. El de un superadministrador acotado **actúa
  como administrador de esa organización** (#238, 2026-10-07): conservar el rol dejaba pasar al
  token a todas allí donde se mira `is_superadmin` antes que las organizaciones. **Y como
  administrador entra sólo en los módulos de oficio y en los concedidos**: un superadmin no suele
  tener concesiones, porque entra por su rol, así que un token acotado suyo para `chatbots`,
  `informes`, `automatizacion` o `agentes` recibe 403 de módulo. Sirve para lo que no pide módulo
  (`actividad:write`) o lo pide de oficio (`agentes:consulta`); para lo demás, sin acotar o emitido
  por un administrador de esa organización.
- **Quien entra con la cuenta institucional queda en la organización de la institución**
  (`SAML_ORGANIZACION_ID`, que usa también el login de Google), y se le vuelve a poner en cada
  entrada: asignarla a mano no dura.

**Superficie.** `core/auth/` (`tenancy.py`, `modulos.py`, `pat/`) · `core/ambito.py` ·
`auth_router`, `hub_users_router`, `hub_modulos_router` · `saml_auth_router`.

**Invariantes.** I5, I6, I8, I9.

**Madurez**: `producción`.

**Abierto.**
- **El SSO institucional no tiene fecha.** El mecanismo está (`resolve_role` con tres niveles,
  grupos en el claim), pero sin IdP configurado no se puede cerrar.
- **Una persona administrando varias organizaciones** no es representable hoy: `organizacion_id`
  es una columna. El camino está escrito (tabla puente que la sustituya), y nadie lo pide aún.
- **Tres tablas de identidad sin unificar** (`SuperAdminAccount`, `AdminAccount`, `HubUser`); la
  cuarta, `ClientAccount`, no la usaba nadie y se retiró en #249. Merece bloque propio con
  inventario delante; es la parte con riesgo real.

---

### 5.7 Administración de plataforma y cascada de configuración

**Qué hace.** Permite configurar la plataforma sin acceso a la base de datos, que es lo que no se
le puede pedir a otra administración que despliegue esto.

**Garantiza.**
- Cascada **plataforma → organización → chatbot → configuración efectiva**. En una tabla
  `heredable`, **nulo significa «hereda de plataforma»**, y se puede **volver a heredar** por API.
- `core/auth/tenancy.py` decide **quién puede ver qué**; `core/ambito.py` decide **qué fila gana**.
  Son dos capas y no se confunden.
- El panel ofrece siempre lo que el contrato declara (I7), y las acciones que el servidor concede
  (I6).

**Superficie.** `hub_organizaciones_router` (valores por defecto), `hub_llm_configs_router`,
`hub_prompts_catalog_router`, `hub_themes_router`, `hub_opciones_router` · pantallas
`/plataforma/*`.

**Madurez**: `producción`.

**Abierto.** Bloque **PLG**: los perfiles de grafo son un `Enum` cerrado, así que **un perfil de
terceros no cabe por construcción** —contradice I4—, y las estrategias no son seleccionables por
configuración. El bloque las abre por *entry points*, con el núcleo entrando por el mismo
mecanismo, y declara los protocolos **inestables (0.x)** a propósito: han cambiado dos veces en un
mes por medición, y congelarlos hoy sería congelar errores conocidos.

---

### 5.8 Publicación, despliegue y operación

**Qué hace.** Sirve lo público en un dominio institucional y despliega sin intervención manual.

**Garantiza.**
- Reparto de rutas en un solo fragmento de Caddy: `/` portada del corpus, `/cercador` y
  `/gerencia` los buscadores, `/html/<norma>.html#art-63` sin cambiar de forma, `/api/*` y
  `/health` la aplicación, `/panel/` el panel y su login.
- **El despliegue sólo dispara con `push` a `main`.** El trabajo va en `desarrollo`; CI y DCO
  corren en las dos ramas.
- Las migraciones se aplican **antes** de cambiar la imagen, con `alembic current` en el log, y hay
  vuelta atrás si el servicio no responde.
- **Portabilidad**: el DSN por variable de entorno y los ficheros por `fsspec` (I11), así que el
  mismo código sirve en GCP, en un S3 local o en AWS cambiando variables.

**Superficie.** `deploy/vm/Caddyfile` · `.github/workflows/ci.yml`, `.github/workflows/deploy.yml` y `.github/workflows/dco.yml` ·
[`DESPLIEGUE_PROTOTIPO_GCP.md`](DESPLIEGUE_PROTOTIPO_GCP.md).

**Madurez**: `producción` — sirviendo desde el 2026-08-31; dominio institucional desde el
2026-09-02.

**Abierto.**
- El certificado caduca el **19-03-2027** y no se renueva solo.
- **Dominio y sitio de corpus por organización**: hoy es un despliegue, un dominio, un sitio
  (`CORPUS_SITE_BASE_URL` es global). Sería una columna anulable con la cascada existente.
- La pila local de `torch` se paga entera en memoria y arranque aunque se usen embeddings por API;
  hacerla extra opcional está anotado como candidato, no hecho. **El modo edge sigue
  necesitándola**, así que puede volverse opcional pero no desaparecer.

---

### 5.9 Registro de actividad IA y servicios hacia fuera

**Qué hace.** Da a una organización un sitio donde las herramientas de IA que usa **fuera** de la
plataforma —asistentes de escritorio, agentes de código, integraciones propias— declaren qué
usaron, para qué y sobre qué categorías de datos; y les ofrece la anonimización de la plataforma
para que no tengan que resolver la PII por su cuenta.

Es **registro de gobernanza**, al servicio de la conservación de registros del AI Act (arts. 12 y
26) y del registro de actividades de tratamiento del RGPD (art. 30). No es trazado técnico: el
detalle de lo que pasa dentro de la plataforma lo cubre la observabilidad interna, que desde
la issue #18 es una y no dos — hasta entonces 72 mensajes de diez módulos que corren en el
servidor salían por la salida estándar sin pasar por ella (I16).

**Garantiza.**
- **Metadatos sí, payloads no.** El contrato del evento no declara ningún campo de contenido y
  rechaza los que no declara. Mandar el prompt no lo registra: **falla con 422**. Si hace falta
  evidencia, va el **SHA-256** validado en forma, nunca el texto.
- **El servicio de anonimización no registra el texto** que recibe: ni en la base ni en el log,
  tampoco a nivel DEBUG.
- **La organización del evento se deriva del token**, no viaja en el cuerpo: mandarla es 422 y no
  se ignora en silencio.
- **Escribir exige un PAT y leer exige una sesión**, y en los dos casos al revés no se puede. Una
  sesión de navegador que escribiera permitiría fabricar entradas del registro; un PAT que leyera
  daría a cada integración una ventana a la actividad de toda la organización.
- **El MCP remoto no tiene credencial propia**: el token es el que presenta cada petición
  entrante. Un PAT en el entorno del servicio uniformaría a todos sus clientes bajo una identidad
  y el registro no distinguiría a nadie.
- **Paginar no repite ni pierde filas**: `ocurrido_en` lo declara quien registra y los empates son
  normales, así que el orden lleva desempate por `id`.
- **Quien integra recibe el contrato por el canal que use**: el esquema de la tool MCP declara
  campo a campo lo que el evento admite, y un guardarraíl impide que se separe del contrato del
  servidor. Los códigos de `categorias_datos` los sirve
  `GET /api/v1/actividad/categorias`, y el rechazo de un campo de contenido **explica la regla y
  señala `payload_hash`** en vez de decir «campo no permitido».
- **El catálogo de categorías se anuncia y no se impone**: el `POST` acepta códigos que no estén
  en él, y los sin catalogar se ven en el panel tal como llegaron. Rechazarlos convertiría «esta
  categoría no está dada de alta» en «este uso de IA no queda registrado».

**Superficie.** `contracts/actividad.py`, tabla `hub_actividad_ia` (operacional) ·
`actividad_router` y `anonimizacion_router` (`Deploy: edge`) · `mcp_server/http_server.py` y
`mcp_server/tools/actividad.py` · catálogo de categorías en `hub_vocabulary_terms`, eje
`categoria_dades`, con su semilla en `core/actividad_categorias.py` · pantalla `/registro`
(módulo `registro`) · [`REGISTRO_ACTIVIDAD_IA.md`](REGISTRO_ACTIVIDAD_IA.md).

**Invariantes.** I5, I8, I12.

**Madurez**: `producción` — desplegado el 2026-09-07, junto con VAS. El registro de actividad IA
sirve en la VM y sus rutas responden autenticadas.

**Abierto.**
- **Nadie ha registrado nada real todavía.** Lo que falta no es código: es que una herramienta
  externa se conecte con un PAT y confirme que el contrato le sirve tal como está.
- **Sin política de retención.** Un registro de conservación acabará necesitando decir cuánto se
  guarda y qué pasa después; hoy crece sin límite y sin purga.
- **Las categorías sembradas están pendientes de validación** por quien lleve el registro de actividades
  de tratamiento. Son un punto de partida convencional; cambiarlas es un `UPDATE`, y por eso el
  catálogo vive en tabla y no en código.
- **Una organización creada después de la migración nace sin catálogo** y recibe una lista vacía.
  Asumido: sembrarlo en el alta fijaría en código un vocabulario que va a cambiar.
- **La anonimización no ofrece elegir política**, a propósito: se añade cuando un consumidor real
  diga qué necesita.
- **Sin token de servicio no personal.** El PAT pertenece a una persona, así que la actividad de
  una integración cuelga de quien emitió su token; si la reunión lo pide, es un prompt, no un
  rediseño.

---

### 5.10 Verificaciones como servicio

**Qué hace.** Presta a quien desarrolla fuera tres comprobaciones que la plataforma ya se aplica a
sí misma: el contrato de citas, el estado de vigencia de un documento del corpus y la auditoría
estática de código. Es lo que hace literal la frase «definidos los parámetros de gobernanza, la
UADTI desarrolla fuera con registro por API dentro».

Las tres son **deterministas** —la misma entrada da la misma salida—, así que exponerlas no crea
una segunda fuente de verdad.

**Garantiza.**
- **No hay segunda implementación.** Cada servicio envuelve la función que usa el motor
  (`aplicar_contrato`, `marca_de_vigencia`/`aviso_para`, `ScriptSecurityAuditor.audit`), y un test
  de paridad por servicio compara el veredicto de la API con el de la función. Si el servicio
  necesita algo que la función no da, se cambia la función y el motor lo hereda.
- **El texto no se guarda.** Ni la respuesta que se verifica ni el código que se audita tocan
  registros ni base de datos; de la auditoría se conserva sólo el SHA-256. Los dos endpoints que
  reciben material ajeno **no piden sesión de base de datos**, que es más fuerte que recordar no
  escribir.
- **Sólo la auditoría registra evento.** Auditar es un acto de gobernanza y tiene que constar
  —quién auditó qué hash, con qué nivel y cuándo—; verificar citas o consultar vigencia son
  comprobaciones sin estado, y un evento por comprobación duplicaría el registro sin decir nada
  nuevo. Está en un test para que no se «arregle» en ninguno de los dos sentidos.
- **La vigencia respeta la tenencia y el filtro cerrado**, y lo que no cumple da **404 y no «no
  validado»**: el propio título de la respuesta confirmaría que el documento existe.
- **Las reglas del auditor se publican desde el código**, leyendo sus `frozenset`. Es lo que
  permite pedirle a la UADTI que las contraste con las Guías Operativas Técnicas sin que el
  documento y el sistema puedan divergir.
- **Un scope para los tres**, `verificaciones:use`: son la misma capacidad, y partirlo obligaría a
  pedir tres permisos para un caso de uso.

**Superficie.** `verificaciones_router` (`Deploy: edge`) · `agent/citation_validator.py`
(`aplicar_contrato`), `agents_hub/services/retrieval/vigencia.py`, `redaccion/services/script_auditor.py`
(`REGLAS`, `caja_de_herramientas`) · `core/urls.py` · `mcp_server/tools/verificaciones.py` ·
[`GOVERNANCA_PER_API.md`](GOVERNANCA_PER_API.md) §4.4-4.6.

**Invariantes.** I1, I2, I5, I8, I13.

**Madurez**: `producción` — desplegado el 2026-09-07, junto con REG, del que es prerrequisito.
Probado y verificado en vivo con un PAT real y una sesión MCP real.

**Abierto.**
- **Nadie ha desarrollado nada fuera todavía.** Lo que falta no es código: es que la UADTI diga si
  quiere la auditoría como servicio, que es la pregunta que `GOVERNANCA_PER_API.md` §5 le hace.
- **Quedan tres candidatos** sin planificar (§4.1, §4.2 y §4.3 de ese documento): los parámetros
  de gobernanza de un caso de uso, el depósito de manifiestos y los asistentes externos
  registrados con escenarios. Esperan a la primera aplicación externa real.
- **La cuota no se consume.** El plan decía «cuenta como interacción del PAT en la cuota de
  organización/mes», y el contador de SEC.4 está en **tokens**: una verificación no consume
  ninguno, y sumarle tokens falsos haría que el presupuesto que un administrador fijó en tokens se
  lo comieran operaciones que no llaman a ningún modelo. Se respeta el límite y no se inventa
  consumo. **Consecuencia asumida y anotada**: acotar el volumen bruto necesitaría un límite de
  frecuencia, que la plataforma no tiene.

---

---

### 5.11 Apartados que se mantienen solos

**Qué hace.** Un apartado del portal que se actualiza de forma permanente —jornadas, eventos,
becas— se parametriza como **sección** dentro del proceso de curación, con su patrón, su cadencia
y su responsable, y a partir de ahí la plataforma lo mantiene: ingiere lo nuevo, reingiere lo que
cambió y retira lo que desapareció.

**Garantiza.**
- **Curación una vez, automatización después.** Una sección nace en modo `manual` y sólo automatiza
  cuando alguien lo dice. En `manual`, una baja deja un aviso y **no toca el corpus**.
- **El censo se acota al ámbito rastreado.** Una pasada de sección compara contra las páginas de
  esa sección; fuera del ámbito no declara nada, ni baja ni cambio.
- **Nada entra al corpus con hallazgos bloqueantes**: la automatización no tiene menos criterio
  que el curador al que sustituye. La página bloqueada sigue siendo candidata, y la pasada
  siguiente la vuelve a considerar.
- **Lo que el rastreo ve nuevo o cambiado no se pierde por una interrupción** (#247). La señal
  vive en la página (`pendiente`) y sólo la quita el job cuando ha procesado la página; un
  reinicio a mitad, un fallo de reingesta o una puerta de calidad la dejan para la pasada
  siguiente. Antes dependía de la memoria del rastreo, y una página cambiada podía quedarse con
  su copia vieja en el corpus sin ningún aviso.
- **Ninguna retirada masiva silenciosa**: por encima del umbral del ámbito (30 % por defecto) no
  se retira nada y queda el aviso con las cifras.
- **Todo lo que hace queda escrito** en un diario por pasada, con el ámbito que cubrió; también la
  pasada que un reinicio cortó (#360).
- Los parámetros de una sección **heredan del sitio**: nulo hereda, y lo puesto gana.

**Superficie.** `modules/curation/secciones.py`, `quality_job.py`, `diario.py` ·
`hub_web_sections`, `hub_crawl_runs` · `hub_sites_router` (`/hub/sites/{id}/sections`, `/runs`) ·
panel de secciones y diario en `/curation/sites`.

**Madurez**: `construido` — ciclo completo verificado contra un portal controlado (nueva que
entra, cambiada que se reingiere, desaparecida que se retira, y el resto del sitio intacto). Sin
desplegar. La receta está en `docs/SECCIONES_DINAMICAS.md`.

**Abierto.** La **caducidad editorial**: un evento que ya ocurrió sigue publicado, así que para la
plataforma no ha desaparecido y el asistente puede citarlo. No se implementa porque no es una
decisión técnica — depende de quien publica el contenido. Las cuatro opciones y a quién le toca,
en `docs/SECCIONES_DINAMICAS.md` §6.

### 5.12 El catálogo de funciones

**Qué hace.** Una extracción determinista —contar las filas de un fichero de gastos, leer los
importes de un PDF— se escribe **una vez** como *función* con su contrato declarado, y las
plantillas de informe la **referencian** por `función@versión` en vez de llevar el código
copiado. Antes de FUN, aprobar un script lo incrustaba en el bloque de cada plantilla: dos
plantillas con la misma extracción eran dos copias y dos aprobaciones, y un error se arreglaba N
veces.

**Lo que garantiza.**

- **Registrar es compartir, y es automático** (nivel 2 de la Instrucció 02/2026): declaración
  responsable + auditoría sin hallazgos críticos + sandbox superado, y la versión queda usable de
  inmediato **sin que nadie la apruebe**. La revisión humana viene después, con muestreo
  aleatorio, y puede pedir correcciones, reclasificar el alcance o suspender.
- **Una versión registrada es inmutable y el anclaje aguanta**: publicar la v2 **no cambia
  ninguna plantilla** anclada a la v1. Adoptar es una decisión de quien mantiene la plantilla.
- **Nada falla en silencio**: una función retirada o suspendida hace fallar el bloque anclado en
  alto, con el nombre y el motivo.
- **Dos responsabilidades separadas**: suspender es de quien revisa, retirar de quien escribe, y
  revisar es siempre de otra persona.
- **Dos orígenes por el mismo camino**: *autoservicio* (el código vive en el catálogo, con
  sandbox) y *empaquetado* (el código vive en el repositorio de un equipo y llega por *entry
  point* `govgenai.funciones`, con anclaje por mayor de semver). Un solo contrato, un solo
  validador, un solo resolutor.
- **Se puede ejecutar desde fuera** con un PAT y el scope `funciones:execute`, con versión
  explícita y un evento en el registro de actividad de IA — metadatos, nunca payloads.
- **Un agente de código registra los cuadernos que escribe** (#236): con un PAT con
  `funciones:register`, o por MCP con `registrar_cuaderno`, que lo marca como escrito por IA. El
  catálogo se lee con ese alcance o con `funciones:execute`.

**Dónde vive.** `modules/redaccion/funciones_service.py`, `funciones_acciones.py`,
`funciones_resolver.py`, `funciones_paquete.py`, `contracts/funciones.py`; routers
`/api/v1/funciones` y `/api/v1/funciones/{id}/run`; catálogo y cola de revisión en
`/automatizacion/funciones`. **Módulo de acceso `automatizacion`** desde el 2026-10-05: antes era
`informes`, y una función —sobre todo una externa— no produce ningún informe. Las plantillas usan
las funciones por dentro, al ejecutar el workspace, así que redactar no exige este módulo.

**Madurez**: `producción` — desplegado por partes entre el 2026-09-29 (orígenes externos y
decisiones de la institución, PR #189 y #192) y el 2026-10-02 (funciones de tarea, PR #210 y
#212). Antes, ciclo completo recorrido contra la base de desarrollo (registrar sin aprobación, dos
plantillas ancladas a v1, publicar v2 sin tocarlas, adoptar v2 en una, suspender con motivo y ver
fallar sólo esa, reactivar), más el paquete demo instalado y desinstalado de verdad. El contrato
completo está en `docs/CATALOGO_FUNCIONES.md`.

**Decidido el 2026-09-29** (issues #121, #122 y #123), que era el punto abierto de este bloque.
La **regla de ejecución local del nivel 2 es un suelo y no un techo**: no obliga a ejecutar en la
plataforma y tampoco lo impide, y como ejecutar dentro da más control, es **preferible**. No hace
falta excepción escrita. Usar la plataforma **vale como la declaración** que el nivel 2 exige, y
**es voluntario**: por eso las funciones de origen externo son la otra mitad permanente del
catálogo y no un plan B.

Con ello quedan fijados: el **ecosistema autorizado** (17 módulos desde que AUT.9 aplicó la
ampliación aprobada —`python-docx` y `pymupdf`—; **la red saliente entró después**, el
2026-09-30, y sin tocar la respuesta anterior: sólo `GET`, sólo `https`, sólo a orígenes
declarados **comprobados en cada redirección**, con tope de tamaño aplicado mientras se lee, y la
baja la plataforma y no el guion), el **plazo de revisión
posterior** —30 días naturales, que avisan sin bloquear— y **quién revisa y suspende**: el
administrador de la organización autora o el superadministrador, nunca quien escribió.

**Y la revisión de la OIATI se hace fuera de la plataforma**, a partir de la autodeclaración de
categorías. No hay encaminamiento automático ni lo va a haber: una función que esperase a ese
pronunciamiento sería aprobación previa, que es lo que el nivel 2 prohíbe.

La comparación honesta con la Instrucció sigue en `docs/CATALOGO_FUNCIONES.md` §4 — y es **una
lectura nuestra del texto, no algo que el texto prevea**: la Instrucció no nombrará la
plataforma mientras sea un desarrollo experimental.

### 5.13 Utilidades de uso directo

**Qué hace.** Operaciones sueltas sobre un fichero que alguien tiene en el escritorio y que hoy
hace en webs que no aseguran el RGPD: **unir, dividir y optimizar PDF** (#190) y **anonimizar un
CSV o un Excel para compartirlo** (#191), revisando antes la regla de cada columna y cómo queda.
No son funciones del catálogo ni pasos de un flujo. Lo que la plataforma aporta no es la capacidad
sino el **trayecto**.

**Lo que garantiza.**

- **Nada se guarda**: el fichero entra en la petición y sale en la respuesta, sin
  `StorageService`. Un PDF de más de 1 MB pasa por un temporal de la petición mientras se valida,
  que se cierra —y con eso se borra— al leerlo. No queda nada que borrar ni ningún plazo que
  cumplir.
- **Queda constancia, sólo de metadatos**: quién, cuándo, qué operación, cuántos ficheros, páginas
  o filas, qué regla a cada tipo de columna y la huella de lo que entró. **Nunca el nombre del
  fichero ni su contenido**, con el mismo contrato que el registro de actividad (§5.9).
- **Cada uso se anota en el registro de una organización**: la de quien opera o, si no pertenece
  a una sola —el superadministrador—, **la elegida en el selector del panel**, comprobada en el
  servidor: nadie anota en el registro de una organización que no gestiona. Sin ninguna, no se
  opera, y el mensaje dice que se elija una.
- **La anonimización no se descarga sin revisión**: hay que ver la vista previa de las reglas
  actuales y confirmarlo, y lo comprueba el servidor. La vista previa **es** la descarga —misma
  semilla sobre el fichero entero—. **No se promete anonimato**: es seudonimización asistida, la
  pantalla lo dice, y la responsabilidad de lo que se comparte es de quien lo comparte.

**Dónde vive.** `modules/utilidades/` (`pdf.py`, `anonimizar.py`) sobre el motor de
anonimización de `redaccion`; router `/api/v1/utilidades`; pantallas en `/utilidades`. Módulo de
acceso `utilidades`, **de oficio**: lo tiene cualquier persona de la plataforma sin concesión
(§5.6), porque lo que sustituye son webs que cualquiera usa.

**Madurez**: `producción` — desplegado el 2026-10-02 (PR #212), tras verificarlo en el navegador
contra el backend de desarrollo con ficheros sintéticos: las tres operaciones de PDF y la
anonimización de punta a punta. El PDF se procesa con MuPDF **en el proceso de la API**; el sandbox sería más seguro
frente a un PDF malicioso, y es una decisión abierta.

### 5.14 Agentes de unidad

**Qué hace.** Una unidad de la organización —contratación, control interno, calidad— publica un
**agente**: un prompt, una carpeta de documentos en el almacén de la organización y un colectivo
que puede usarlo. **Ninguna de las tres cosas es código**, y el modelo lo pone el asistente
general de la organización. La plataforma cataloga, acota y gobierna (#172) y guarda el
**índice**: una ficha por documento —URL, título, resumen, vigencia— sobre la que se seleccionan
los documentos de cada **consulta**, que devuelve el prompt del agente con los enlaces (#173,
#175). El índice lo mantiene un guion (#174) y los agentes se usan también desde una extensión
del navegador (#176).

**Lo que garantiza.**

- **Registrar es publicar**, como en el catálogo de funciones (§5.12): sin aprobación previa.
  Publicar exige el módulo `agentes`; **usarlo no**, porque el catálogo se ofrece a su colectivo.
  El agente es de la organización de quien publica, o de la elegida en el panel si no pertenece a
  una sola.
- **Sin declaración no se publica**: finalidad, responsable, colectivo y **fecha de revisión
  prevista**, que no puede haber pasado. La unidad se declara como texto: la plataforma no tiene
  unidades.
- **El colectivo dice quién, no cuánto**: toda la organización o una lista de grupos del IdP. **La
  organización va siempre primero**, y los grupos se comparan sin mayúsculas. Con el login de
  Google no llegan grupos, así que un agente por grupos no se le ofrece a nadie; la pantalla lo
  dice.
- **Suspender es de quien revisa, retirar de quien publica** —y del administrador de su
  organización, por si quien lo publicó ya no está—. Revisa el administrador de la organización o
  el superadministrador, **nunca quien lo publicó**, aunque sea un superadministrador que publicó
  en la organización elegida sin pertenecer a ella. Suspender exige motivo y deja
  de ofrecerlo; revisar no cambia nada de lo que se ofrece. Corregir es versionar: se ofrece la
  última versión.
- **Una revisión vencida avisa, no oculta**: el agente sigue ofreciéndose marcado. Dejar de
  ofrecerlo es decisión de quien revisa.
- **El catálogo no lleva el prompt**: lo entrega la consulta, que es lo que se registra.
- **La consulta devuelve prompt y URL, nunca contenido** (`POST …/consulta`, token con alcance
  `agentes:consulta`, sin exigir el módulo): el prompt del agente, la pregunta, los enlaces y una
  **instrucción de abstención literal** —si no puede abrir los documentos, que lo diga—. Hay dos
  puertas independientes: la plataforma selecciona y el almacén autoriza. **No se comprueba si cada
  enlace se puede abrir**, porque la plataforma sólo podría hacerlo con su propia identidad.
- **Cualquiera consulta desde el panel**: entrada «Agentes», pestaña «Consultar» (módulo
  `consulta_agentes`, de oficio); publicar y gestionar es la otra pestaña, con el módulo
  `agentes`. Ve el catálogo de su colectivo, prepara el prompt y lo copia para pegarlo en el
  asistente general; desde la extensión, además, se inserta directamente en Gemini (#215, más
  abajo). Retirar el módulo del catálogo apaga la consulta para todos.
- **El adjunto, en tres niveles que declara la unidad** (#218): `no`, `opcional` —quien pregunta
  dice en cada consulta si adjunta— u `obligatorio`, un agente de revisión. Con adjunto, quien
  consulta lo pega con el prompt en el asistente, los enlaces pasan a ser **el criterio** con el
  que se analiza, y la abstención cubre también el adjunto que no llega. **La plataforma no ve el
  adjunto nunca**, así que tampoco puede registrarlo; lo gobierna el asistente general. Como la
  selección sólo ve la pregunta, la pantalla pide describir en ella el documento.
- **La lengua de la respuesta es una declaración del agente** (#218): la de la pregunta, o siempre
  castellano o siempre valenciano —los pliegos, las resoluciones—. **La instrucción la añade la
  plataforma al componer**, como la abstención, para que se cumpla aunque la unidad no la escriba;
  «la de la pregunta» es la lengua en que está escrita, no la de la pantalla. El asistente de
  prompts recibe las dos declaraciones para no repetirlas ni contradecirlas.
- **El uso va al registro de actividad (§5.9) sin la pregunta**, con el hash del prompt
  entregado; qué documentos se ofrecieron y con qué puntuación, a `hub_agente_consultas`.
- **Las conversaciones se guardan como las de los chatbots** (#216; decisión del usuario,
  2026-10-03: son conversaciones de trabajo sobre documentos de la organización, quien las tiene
  sabe que se registran, y prevalece la calidad de las respuestas). Cada agente tiene un **modo**:
  en `validacion`, el de partida, la consulta guarda la pregunta y la extensión manda la respuesta
  que leyó en el asistente —o por qué no pudo leerla, que cuenta la cobertura—; en `incidencias`,
  sólo se guarda lo que quien lo usa **informa** como inadecuado, con su pregunta y su respuesta.
  El modo lo cambian quien publica y quien revisa, y el catálogo y la consulta lo anuncian para que
  la pantalla avise. Sólo quien consultó manda la respuesta y la valoración de su consulta; un
  informe lleva un motivo de los que sirve la plataforma. **Lo que no se puede saber**: la
  respuesta es la que leyó la extensión; si la persona la regeneró o siguió conversando, eso no
  llega. Y sin plazo de conservación, como las de los chatbots: el reglamento de archivo no lo fija.
- **El índice es de fichas, no de documentos**: la plataforma guarda la URL y el resumen, **nunca
  el documento**, que autoriza el almacén. Un vector por ficha, hecho **sólo del título y el
  resumen**: cambiar la vigencia o un metadato no re-embebe.
- **Cargar es dar el estado completo**, por API con un token `agentes:indice` o subiendo la hoja
  en CSV o Excel. Lo que no viene se retira, lo que no cambió no se toca, y una hoja incoherente
  no se carga a medias. Las cargas de un mismo agente se hacen de una en una.
- **El índice se mantiene solo** (#174): un guion de Apps Script, **uno para todas las unidades**,
  versionado y servido por la plataforma con su huella, corre a diario en el Drive de la unidad
  con su cuenta, resume con Gemini sólo lo nuevo o cambiado y manda el índice. **Los documentos no
  salen de Google.** El prompt de resumen lo sirve la plataforma, versionado; cada ficha anota con
  qué versión se hizo y se cuentan las desfasadas, pero **regenerar es decisión de la unidad**.
- **El guion extrae los datos de la consulta al resumir** (#220): si el agente declara datos
  ligados a una columna del índice, su prompt de resumen —el del agente, que sirve la plataforma—
  los pide detrás de una línea fija, y el guion los guarda en esas columnas de la hoja y los manda
  como datos del documento. **El resumen no los lleva**: es lo que se embebe. En una lista sólo vale
  una de sus opciones; lo que la unidad escribe a mano se respeta —sólo se rellenan las celdas
  vacías— y cualquier columna que añada se conserva. La versión del prompt sigue a lo que se
  extrae, así que cambiar los datos deja desfasado lo resumido antes, y se cuenta contra la versión
  **de ese agente**.
- **Un índice parado, o incompleto, se ve**: se apunta cuándo llegó por última vez —también sin
  cambios— y, si el guion lleva más de `INDICE_SIN_ACTUALIZAR_DIAS` sin mandarlo, el agente se
  sigue ofreciendo marcado. El guion manda cuántos documentos hay en la carpeta, y se ve cuántos
  no tienen ficha: un documento que no llega no existe para el agente y nadie recibe un error.
- **Un asistente propone el prompt** (#213): la unidad describe para qué quiere el agente y el
  modelo de nivel 1 de la organización propone un prompt que **no se guarda**: va al formulario
  para editarlo. Sabe lo que la plataforma añade siempre —la pregunta, los enlaces y la
  abstención— para no repetirlo, y se le prohíbe inventar normas, plazos o importes. El uso va al
  registro de actividad sin el texto, y la versión publicada con él lo declara
  (`autoria_prompt = ia`), como la autoría en el catálogo de funciones.
- **El token del guion lo emite quien publica** y sólo vale para cargar el índice: un módulo
  puede abrir un alcance que su rol no tiene (`agentes` → `agentes:indice`), y la gestión de los
  agentes —publicar, retirar, emitir tokens— exige la sesión de una persona, no un token.
- **La calidad de un agente se ve y se revisa** (#217): quien lo publicó y quien lo revisa —nadie
  más— ven sus conversaciones e informes, de lo más reciente a lo más antiguo, con la pregunta, los
  datos, los documentos ofrecidos con su título y puntuación, la respuesta leída y la valoración, y
  **sin decir quién preguntó**. Se filtran por modo, valoración, motivo y lo pendiente; cada una
  admite un veredicto `good`/`bad`/`mixed` con nota, el mismo vocabulario que la revisión de los
  chatbots. Cada informe lleva una **pista** que calcula el servidor según el motivo —el almacén,
  el índice, el prompt o la selección— y la ficha cuenta consultas, respuestas leídas e informes
  sin revisar.
- **La extensión del navegador es la misma consulta, al lado del asistente** (#176): un panel
  lateral con el catálogo, que pide el prompt a la API —lo que queda registrado— y lo copia.
  Se conecta con la cuenta
  de la persona: la página `/extension/conectar` del panel, con su sesión y un botón explícito,
  emite un token **sólo `agentes:consulta`** que **caduca a los 30 días**, y sólo lo entrega a una
  extensión declarada en `AGENTES_EXTENSION_IDS`; vacía, no se conecta ninguna. Las conexiones se
  ven y se revocan en «Consultar». El catálogo exige ese alcance a un token. **No es un control de
  acceso**: el asistente se usa igual sin ella, y quien guarda un prompt copiado lo reutiliza sin
  pasar por la plataforma. Lo que da es que el camino cómodo sea el registrado.
- **En Gemini, la extensión inserta el prompt y lee la respuesta** (#215). **No envía**: lo envía
  la persona, que en un agente de revisión tiene que adjuntar antes su documento. Actúa sólo en la
  página de Gemini, con permiso opcional que pide al usarla. **Los selectores son datos que sirve
  la plataforma** (`hub_asistente_adaptadores`), versionados, y los cambia sólo el
  superadministrador, desde «Agentes → Integración con Gemini», sin publicar la extensión. Si
  insertar falla, copia; si un selector deja de casar, la extensión **avisa de cuál** y la
  plataforma marca la integración como rota, contando sólo los avisos de la versión vigente.
  **Lo que no puede garantizar**: que Gemini no cambie su página. Las instantáneas de su página en
  `extension/instantaneas/` hacen que una corrección no rompa lo que ya funcionaba; el aviso de
  campo dice cuándo ha cambiado, no lo evita. Y un **canario diario** (`extension/canario/`) lo
  prueba antes que nadie: inserta, envía y lee en una conversación temporal con el adaptador
  vigente, y si algo no casa avisa como lo haría la extensión y guarda la página nueva. Corre en
  un equipo personal, como tarea programada, porque Gemini sólo se prueba con una cuenta.
- **Los datos de la consulta** (#219): la unidad declara los datos esenciales que tiene que dar
  quien pregunta —en un agente de pliegos, el tipo de contrato y el CPV—, de dos tipos, lista de
  opciones o texto, y una línea de indicaciones. La pantalla pinta el formulario a partir de lo
  declarado; la consulta valida los obligatorios y las opciones; la plataforma los añade al prompt
  y los suma al texto con que se busca. **Si un dato está ligado a una columna del índice, filtra
  en suave**: se excluye la ficha cuyo valor lo contradice y se conserva la que no tiene el dato
  —la ley vale para todos—, con coincidencia por prefijo en los dos sentidos para códigos
  jerárquicos; y se filtra antes de gastar el presupuesto. Por qué: los embeddings van bien con
  conceptos y mal con códigos.
- **Las fichas prioritarias entran antes, si encajan** (#223; decisión del usuario, 2026-10-04:
  un agente general de pliegos, no uno por tipo de contrato). Una columna `prioritario` de la hoja
  marca el pliego tipo o el modelo de la casa; la que pasa el filtro de los datos de la consulta
  entra primero, por similitud entre ellas, y **como mucho la mitad del presupuesto**, para que la
  otra mitad sea de los ejemplos. La marca no dice «siempre»: la del pliego tipo de suministros no
  entra en una consulta de servicios. Es una columna como las demás, así que llega por el guion y
  por la hoja sin cambiarlos.
- **Cada capa puede tener plazas reservadas** (#228; reparto acordado con el usuario el
  2026-10-05). La unidad declara, por agente, cuántas plazas de cada consulta van como mínimo a una
  capa —el valor de la columna `capa` del índice, sin distinguir mayúsculas ni acentos—, y dentro
  de la capa se elige por similitud. Por qué: cientos de ejemplos ganan en similitud a la ley y a
  la doctrina, y la redacción necesita las tres cosas. Las prioritarias cuentan para la cuota de su
  capa y **no ocupan plazas reservadas a otra**: el mínimo declarado manda sobre la prioridad; la plaza que una capa no llena vuelve al reparto general; las reservas no suman más que el
  presupuesto ni repiten capa, y se aplican después del filtro de los datos de la consulta.
- **Se pueden pedir más documentos en la misma conversación** (#225; decisión del usuario,
  2026-10-05: con esto, el primer lote sólo tiene que ser un buen punto de partida). Quien consultó
  escribe qué le falta y puede cambiar los datos; se busca **con ese texto, no con la pregunta**, y
  **nunca se repite** lo ya ofrecido en la conversación, con las mismas reglas de selección sobre lo
  que queda. Lo que se pega es corto —el texto y los enlaces nuevos, sin el prompt del agente—, en
  la misma conversación del asistente. Cada ampliación es una consulta más, ligada a la primera, con
  su fila en el registro de actividad; sólo la pide quien hizo la consulta.
- **La selección nunca pasa del presupuesto** que declara el agente —de 1 a 10 documentos, 5 por
  defecto— y **lo no vigente no ocupa plaza**: el filtro va en el `WHERE`. Un índice embebido con
  otro modelo no se compara: se dice que hay que volver a cargarlo.

**Dónde vive.** `modules/agentes/acciones.py` (quién puede qué y quién lo ve) y
`routers/agentes_router.py`: `/api/v1/agentes` para la gestión y `/api/v1/agentes/catalogo` para
quien usa; `modules/agentes/indice.py` (cargar y seleccionar) y `/api/v1/agentes/{id}/indice`.
`modules/agentes/consulta.py` compone el prompt en es, ca o en. La extensión vive en
`extension/`, fuera del panel, y se carga tal cual en Chrome. Y por MCP (#226), en los dos transportes:
`catalogo_de_agentes`, `consultar_agente`, `ampliar_consulta` y `cargar_indice_de_agente`
(`mcp_server/tools/agentes.py`), con los mismos alcances; publicar no tiene tool. Tablas operacionales
`hub_agentes_unidad`, `hub_agente_unidad_versiones`, `hub_agente_fichas` y `hub_agente_consultas`.

**Madurez**: `producción` — desplegado el 2026-10-04 (PR #221), con las fichas prioritarias el
2026-10-05 (PR #227) y las reservas por capa y la ampliación ese mismo día (PR #229). Primer agente
real: el piloto del asistente de pliegos para grupos de investigación, en modo validación. La
extensión se distribuye como versión de pruebas, sin publicar en la tienda de Chrome.

---

## 6. Automatización gobernada

**Propósito.** Que una organización sepa qué automatizaciones circulan, quién las usa y con qué
versión, sin ejecutarlas necesariamente. **Sustituye a la «Fase 2 — Automatización documental»**
el 2026-09-23: de aquel plan, la migración de la interfaz quedó vacía al retirar el cliente
NiceGUI, y la de servicios está hecha bajo otros nombres —el catálogo de funciones (§5.12), el
sandbox, el `RunManifest`, el registro de actividad y las verificaciones por API y MCP (§5.9,
§5.10)—. Lo único que quedaba era el agente de ejecución local, y **se descarta** (§10).

**Lo que hay, y que es el tema 4 de [`ROADMAP.md`](../ROADMAP.md)**:

- **Funciones de origen externo**: un cuaderno o un script que corre fuera se registra por su
  hash, con declaración responsable y sin ejecutarlo. Registrar es el canal de compartición; la
  plataforma no puede impedir que se ejecute fuera, y lo dice (§5.12). Cuando corre, la última
  celda lo anota en el registro de actividad con su `funcion_sha256`.
- **Gobernanza para agentes de código**: configuración MCP publicada, para que usar
  `auditar_codigo`, `anonimizar_texto` y `registrar_actividad` sea el camino fácil. Por MCP el
  cumplimiento es **voluntario**, y eso no se disimula: Claude sólo registra si alguien se lo
  pide. **Con el hook de #230 deja de serlo para quien lo instale**: Claude Code anota un evento
  por sesión, con la finalidad que declara el proyecto (`REGISTRO_ACTIVIDAD_IA.md` §4.3.bis).
- **Funciones de tarea**: artefactos de salida, red saliente sólo hacia **orígenes declarados** y
  el ecosistema de módulos ampliado. Abrir la red debilita el argumento de §5.12 («una función no
  puede hablar con nada»), así que es una **clase distinta**, visible y con revisión en plazo.
- **Agentes de unidad sobre el asistente general** (§5.14): el catálogo, el índice, la consulta,
  el guion que mantiene el índice y la extensión del navegador.
- **Las decisiones de la institución** (régimen de ejecución, ecosistema autorizado, quién
  revisa): **tomadas el 2026-09-29**, y escritas en §5.12.

**Madurez**: `producción` — todo lo anterior está desplegado (fechas en §5.12, §5.13 y §5.14).

**Abierto.** Registrar el guion del índice de los agentes en el catálogo de funciones como función
de origen externo, que es donde lo situaba la #174; hoy lo sirve la plataforma con su huella. Y
que el hook de #230 sea obligatorio para todo el personal (configuración gestionada de Claude
Team), que hoy instala cada persona.

---

## 7. Trámites asistidos con IA

**Propósito.** Que una fase de un procedimiento pueda apoyarse en la IA —baremar, redactar un
informe técnico, redactar una resolución— con las garantías del módulo de informes, y que el
resultado vuelva al expediente. **Sustituye al «Gestor de expedientes» de la Fase 3** el
2026-09-23: las administraciones ya tienen gestor, y construir otro lo duplicaba. El plan
anterior lo había adoptado a medias —su nota del 2026-09-01 ya hacía del gestor institucional la
fuente de verdad— pero seguía construyendo tablas de expedientes, grafo con checkpointing,
bandeja de aprobaciones y adaptadores que leen y publican.

**Garantías que el módulo debe cumplir**, y que condicionan el diseño de hoy:

- **El estado del procedimiento tiene un solo dueño, el gestor.** La plataforma **no lo cambia
  nunca**: entrega un resultado y su evidencia. Validar aquí valida el contenido generado; el
  acto administrativo —firmar, notificar, avanzar de fase— sigue en el gestor.
- **HATEOAS estricto**: el frontend **nunca** calcula qué acciones caben. El servidor devuelve
  `acciones_permitidas` sobre la ejecución del trámite, que es lo único que la plataforma posee,
  evaluando estado, clase y rol (I6). Quien no tenga el módulo recibe un array vacío.
- **El cloud orquesta, el edge ejecuta**: con el gestor y la plataforma en el mismo perímetro
  institucional se cumple sin agente ni WebSocket. Es dónde está la máquina, no un programa en el
  escritorio (§10).
- **Un trámite referencia `plantilla@versión` y `función@versión`**, nunca código incrustado.
- **Dos modos de creación y el mismo rastro**: a mano en la plataforma, indicando la referencia
  del expediente, o desde el gestor por API. El manual es el primero y es también el repliegue si
  el gestor no puede llamar hacia fuera.
- **La baremación es determinista y siempre verificada por una persona** (§10).

**Madurez**: `previsto`. Prerrequisito externo: qué gestor, qué puede hacer y con qué entorno de
pruebas. **Ningún dato real entra** antes de que el uso esté clasificado: este módulo sí toca
actuación administrativa y la baremación evalúa a personas, así que no hereda la clasificación de
riesgo de los asistentes informativos.

El detalle, con sus hitos, en el tema 8 de [`ROADMAP.md`](../ROADMAP.md).

---

## 8. Lo pendiente, y por qué está donde está

El detalle vivo —qué bloque, qué prompt, qué modelo sugerido— está en
[`PROJECT_STATE.md`](../planificacion/PROJECT_STATE.md), que es la fuente de verdad del progreso.
Aquí sólo el mapa, para que quien llegue sepa dónde puede aportar:

La vista pública, por temas y con estado, es [`ROADMAP.md`](../ROADMAP.md), que enlaza cada tema
con sus *issues* y sus hitos. Aquí sólo lo que queda por construir y de qué depende:

| Qué | Qué resuelve | Depende de |
|---|---|---|
| **Automatización gobernada** (§6) | Registrar lo que corre fuera y ampliar el catálogo a tareas completas | Decisiones de la institución para el paso a régimen definitivo |
| **Trámites asistidos** (§7) | Baremación, informe de fase y resolución invocables desde el gestor | Qué gestor y con qué entorno; clasificación de riesgo antes de datos reales |
| **RHR** | Revisión humana de respuestas — **el hueco medido de la abstención** | Anotación por lotes |
| **PRC** | El catálogo de procedimientos en el asistente | **Bloqueado**: fichas validadas + consulta de descarga |
| **MT.8** | Vista y permisos por organización, segunda fase de la multitenencia | El piloto en marcha |

**Los mejores puntos de entrada para alguien de fuera**, por criterio de alcance cerrado y riesgo
bajo: el **registro de cuadernos externos** del tema 4 (no ejecuta nada, y ataca un problema real
de cualquier organización que trabaje con cuadernos) y el **informe de fase** del tema 8, que
reutiliza entero el módulo de informes y sirve para probar lo demás.

---

## 9. Cómo se prueba lo que aquí se afirma

**TDD obligatorio**: el test antes del código de producción. Y una jerarquía deliberada:

| Nivel | Qué corre | Cuándo |
|---|---|---|
| Ficheros de test tocados | segundos | durante el desarrollo |
| Directorios tocados + `tests/infra/test_suite_hygiene.py` | segundos a 1 min | al cerrar un cambio |
| `uv run pytest tests` completo | 15-100 min | al cerrar un bloque |

**Guardarraíles que hacen cumplir los invariantes**, y que son la parte de la suite que más protege
a quien llega de fuera:

- `tests/api/test_router_inventory_is_walked.py` — I8 e I9: ningún router sirve datos sin acotar ni
  declara un módulo que no exige.
- `tests/api/test_tenant_isolation.py` y `test_mt16_aislamiento_dos_organizaciones.py` — I5.
- `tests/core/test_mt7_el_inventario_esta_escrito.py` — el inventario de multitenencia no puede
  quedarse viejo.
- `tests/infra/test_el_indice_de_docs_esta_completo.py` — que el índice de `docs/` los liste a
  todos y que ninguna página mande a leer una ruta `docs/…` que quien clona no tiene. Es la otra
  mitad de la pregunta que hacía el de REPO.3, que sólo miraba los enlaces markdown: las dos
  referencias muertas de la portada estaban escritas entre acentos graves y **pasaban en verde**.
- `tests/infra/test_suite_hygiene.py` — mocks sobre clases, `create_all` sobre la base del
  desarrollador, imports a módulos que ya no existen.
- El guardarraíl de I10 en `test_usr8_el_flujo_del_chat_siempre_termina.py`.
- `test_reg3_anonimizacion_servicio.py` — el centinela que comprueba, con `caplog` a **DEBUG**,
  que el texto que se manda a anonimizar no llega a ningún registro.
- `test_reg4_el_mcp_remoto_esta_declarado.py` — que el despliegue del MCP remoto no reciba un
  PAT por entorno. Es el cambio más razonable del mundo para quien no sepa por qué no está.
- `test_reg7_la_tool_declara_el_contrato.py` — que las firmas de las tools MCP y los contratos
  del servidor no divergan (el evento de REG y las peticiones de VAS). Vive del lado del servidor
  porque `mcp_server/` no puede importar `server.app`, y comprobarlo exige tener los dos delante.
- Los tres tests de paridad de VAS: `test_vas1_citas.py`, `test_vas2_vigencia.py` y
  `test_vas3_codigo.py` comparan el veredicto de cada servicio con el de la función que usa el
  motor. Son lo que impide que la comprobación de fuera deje de ser la de dentro.
- `test_vas2_el_pat_lleva_su_organizacion.py` — recorre `PatService.verify` **sin sobreescribir
  el principal**, que es el camino que ningún test de PAT recorría y por donde se colaron dos
  defectos: un PAT sin organización y, con él, `POST /actividad` respondiendo 403 a todo
  integrador real.
- `test_profile_contract.py` — todo perfil que no esté declarado sin configurar tiene que compilar
  y ejecutar.
- `test_img1_ci_construye_y_arranca_la_imagen.py` — que el job `imagen` siga construyendo **los
  `Dockerfile` del despliegue**, sin extras y sin dependencias de desarrollo, y arrancando el
  contenedor hasta `/health`. El conjunto de dependencias que se despliega era el único que no
  probaba nadie, y eso costó 35 minutos de producción caída el 2026-09-15.
- Gate de regresión de recuperación: falla si `recall@5`, `recall@10` o `MRR` bajan más de 0,02
  respecto a la línea base versionada.

**Dos trampas del entorno que cuestan una tarde si nadie las dice:**

- La suite necesita el `.env` y Docker encendido, y no depende de la terminal desde la que se
  lance: los tests que ejecutan un guion localizan por su cuenta el bash de Git en Windows, nunca el
  lanzador de WSL de `System32` (#423).
- **CI corre con `-n0` a propósito.** El paralelismo esconde el estado filtrado entre tests, que es
  justo lo que se quiere cazar. En local manda la velocidad; en CI, la detección.

**Y una lección del proyecto que conviene leer antes de reportar un hallazgo**: en varias ocasiones
una cifra extrema resultó ser un defecto del instrumento y no del sistema, y un guardarraíl llegó a
pasar en verde **recorriendo un directorio inexistente**. Ante un 0, un 100 % o un verde
sospechoso, primero se comprueba que el test mide lo que dice medir.

---

## 10. Qué NO hace la plataforma

Límites deliberados. Están aquí para que nadie los implemente por iniciativa propia creyendo que
faltan:

- **No da asesoramiento jurídico.** Informa citando la norma; la interpretación es de quien tiene
  competencia.
- **No decide.** La IA propone y valora; aprobar es de una persona, y eso es estructural.
- **No genera código de motor en runtime.** Se descartó explícitamente: las estrategias son
  enchufes y los perfiles colecciones, pero el código llega por instalación, no por formulario.
- **No comparte corpus entre chatbots.** Está decidido y no hay que volver a proponerlo.
- **No lleva conversor de documentos en el servidor.** Al corpus entra `.md` conforme al contrato;
  si algo hay que convertir, se convierte antes de llegar.
- **No rastrea portales de la red interna.** El rastreador sólo pide direcciones públicas (I15).
  Esto **va a hacer falta** algún día —una intranet es un portal institucional como otro—, y
  cuando haga falta es una decisión con su diseño: a quién se le permite, contra qué destinos y
  con qué registro. Lo que no es, es quitar el guardia. La válvula
  `CRAWLER_ALLOW_PRIVATE_TARGETS` existe para el portal de pruebas local y producción no arranca
  con ella.
- **No hay shims de compatibilidad.** Si una ruta o un símbolo se retira, se retira: el historial
  de git es la fuente de verdad del pasado.
- **No aísla el código de una función empaquetada.** Una función que llega por *entry point*
  corre **in-process, sin sandbox y con los datos del cliente**: la confianza está en quien la
  instala en el despliegue, igual que en un plugin de pytest. Está aquí y no en la lista de lo
  que falta porque es una decisión: fingir un aislamiento que no existe sería peor que decirlo.
  Lo que sí se valida siempre es la entrada contra su contrato y la salida como `ExtractionResult`.
- **No ejecuta nada en la máquina de quien la usa.** Sin agente de ejecución local: ni RPA, ni
  vigilancia de carpetas, de correo o de web, ni programador de flujos locales, ni *thin client*.
  **Decidido el 2026-09-23**, y hasta entonces este punto vivía aparte porque era un hueco y no
  una decisión. Lo que lo cierra es que los agentes de propósito general con acceso al navegador
  y al escritorio ya cubren ese terreno, en el régimen que las normas de desarrollo ciudadano
  reservan al uso personal; lo que ellos no dan —registro, ecosistema autorizado, revisión
  posterior, anonimización— es lo que la plataforma aporta, y es el tema 4 de
  [`ROADMAP.md`](../ROADMAP.md). Existió como aplicación NiceGUI y se retiró completa el
  2026-09-04 (574 ficheros), con el mapa fichero a fichero en
  [`INVENTARIO_RETIRADA_LEGACY.md`](INVENTARIO_RETIRADA_LEGACY.md).
- **No accede a la nube personal de quien la usa** con credenciales centralizadas: unidades y
  documentos compartidos. La persona sube y descarga; lo que necesite sus credenciales corre
  fuera y se registra. Es el corolario del punto anterior, y lo que las normas de desarrollo
  ciudadano llaman soberanía local.
- **No lleva un gestor de expedientes.** El de la institución es la fuente de verdad del
  procedimiento, y la plataforma **no cambia nunca su estado**: entrega trámites asistidos
  —baremación, informe de fase, resolución— con su evidencia, y quien decide qué hacer con el
  resultado es el gestor. Decidido el 2026-09-23; es §7 y el tema 8 de [`ROADMAP.md`](../ROADMAP.md).
- **No puntúa personas con un modelo.** En una baremación el modelo extrae hechos y redacta la
  motivación; los hechos los verifica una persona y la puntuación la calcula una función
  determinista con el baremo como dato versionado. Es la regla «las tablas las calcula código»
  (§5.5) aplicada a algo que evalúa a personas, y por tanto no negociable.

**Consecuencia para la frontera edge-cloud**, que conviene no malinterpretar: el «modo edge» de
`AGENTS.md` es el servidor desplegado **en la nube del cliente**, no un proceso en su puesto de
trabajo. Los dos modos de despliegue que existen hoy corren el mismo servidor FastAPI, y la
garantía de que los datos no salen de la institución la da dónde está la máquina, no que haya un
programa en el escritorio.

---

## 11. Cómo mantener este documento honesto

Un documento de especificaciones que envejece es peor que no tenerlo, porque miente con autoridad.
Tres mecanismos, en orden de fuerza:

1. **Un test lo comprueba**: `server/tests/infra/test_especificaciones_no_miente.py`. Verifica
   que todos los ficheros y tests que este documento nombra existen, y que los vocabularios que
   enumera —los cuatro ámbitos, los cuatro roles, los tres modos de lengua, los módulos del
   catálogo, los modos de recuperación, los módulos de negocio— son **exactamente** los que el
   código declara. Un valor nuevo o renombrado pone la suite roja, y entonces alguien actualiza
   la única página donde esto se puede consultar. Es el patrón de
   `test_mt7_el_inventario_esta_escrito.py`, y es lo que convierte este documento en verdad
   comprobable en vez de en una foto vieja.

   **Lo que el test no comprueba es la prosa**, y eso hay que decirlo: puede garantizar que
   `enforce_citation_contract` existe, no que siga rindiéndose sin cita. Para eso están los
   tests de cada capacidad, que §9 enumera.
2. **La regla de qué va aquí.** Si un cambio altera lo que el sistema **garantiza**, se actualiza
   este documento en el mismo *commit*. Si sólo altera **el estado del desarrollo**, no se toca:
   eso es `PROJECT_STATE.md`.
3. **Nada de fechas incrustadas** salvo las que son un hecho (un certificado que caduca, una
   medición). La madurez se expresa en cuatro palabras, no con un porcentaje que hay que revisar.

---

## 12. Glosario

| Término | Qué es |
|---|---|
| **Organización** | El inquilino: una universidad, una diputación, un ayuntamiento. `HubOrganizacion` |
| **Partner** | Quien despliega y factura. Puede tener varias organizaciones |
| **Ámbito** (`__ambito__`) | De qué nivel es una tabla: `plataforma`, `organizacion`, `heredable` o `derivada` |
| **Cascada** | Plataforma → organización → chatbot → configuración efectiva. Nulo hereda |
| **Perfil de grafo** | Qué composición de estrategias monta un asistente (`PUBLIC_KB_RICH`…) |
| **Estrategia** | Un enchufe por eje: recuperación, fusión, plantilla, lengua |
| **Modo de recuperación** | `RAG`, `MD_LONG_CONTEXT` o `MD_AGENT_SELECTOR` |
| **Edge node** | Despliegue en la nube del cliente que ejecuta lo operacional |
| **Curación** | Decidir qué contenido de un portal entra al corpus, y cuándo |
| **`RunManifest`** | El registro de qué se ejecutó, con qué versión y sobre qué datos |
| **Bloque** | Unidad de trabajo del plan: una fila de la tabla de `PROJECT_STATE.md` |
