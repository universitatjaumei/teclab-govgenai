# Metodología de desarrollo agéntico por bloques

> Regla operativa para agentes de programación. `AGENTS.md` es la fuente dominante;
> este documento desarrolla en detalle la sección "Ejecución agéntica por bloques".
> Las reglas se enuncian en `AGENTS.md` y aquí se remite a ellas en lugar de repetirlas: si
> ambos documentos difieren, rige `AGENTS.md` y lo que se corrige es este. Las razones están en
> `MARCO_DESARROLLO_AGENTICO.md`.
> Adoptada el 2026-07-27.

El agente ejecuta los pasos del plan de desarrollo **de forma autónoma y secuencial,
por bloques**, sin pedir confirmación entre pasos. La interacción humana se concentra
en tres momentos: el arranque del bloque, las decisiones de criterio, y el cierre del
bloque con sus pruebas manuales.

---

## 1. Qué es un bloque

Un bloque es un **hito de GitHub con sus *issues***: cada *issue* es un paso, y su cuerpo dice el
alcance, los tests y la verificación de cierre. El estado del bloque es el de sus *issues*.

**Así se sigue hoy, y no fue así al principio.** La Fase 1 se escribió como prompts numerados en
`planificacion/fase1/`, y un bloque era una fila de la tabla de planes activos de
`planificacion/PROJECT_STATE.md`, con un cursor que el agente movía al cerrar cada prompt. Ese
sistema sólo funciona con un único escritor: con varias sesiones de agente a la vez se convierte
en un fichero que todas tienen que editar. El cursor dejó de actualizarse el 2026-09-26 y se
conserva como registro. La razón completa está en `MARCO_DESARROLLO_AGENTICO.md` §4.4 y §4.7.

Ejemplos reales de bloques, de las dos épocas:

| Bloque | Pasos |
|---|---|
| Bloque SEC — Endurecimiento de seguridad (Fase 1, prompts) | SEC.1 → SEC.7 |
| Bloque RAG — Refuerzo del retrieval (Fase 1, prompts) | RAG.1 → RAG.14 |
| Automatización gobernada 5 — agentes de unidad (hito 17) | #172 → #176 |
| Endurecimiento y calidad — auditoría del 2026-10-21 (hito 19) | #268 → #285 |

**El bloque es la unidad de interacción.** Una vez arrancado, el agente no informa hasta
cerrarlo (salvo criterios de parada del §3).

Cuando un bloque es muy largo (RAG tenía 14 prompts), el agente puede proponer al
arrancar partirlo en tandas coherentes — p. ej. `RAG.1→RAG.6` (dataset + retrieval) y
`RAG.7→RAG.14` — para que las pruebas manuales lleguen antes. La decisión es del usuario;
si no dice nada, se ejecuta el bloque completo.

### Cómo se arranca

El usuario escribe algo como *"ejecuta el hito 19"* o *"continúa con el bloque en curso"*.
El agente entonces:

1. Localiza el hito y lista sus *issues* abiertas (`gh issue list --milestone "<hito>"`).
2. Lee **verbatim** el cuerpo de cada *issue* del bloque
   (`gh issue view <número> --json body --jq .body`).
3. Comprueba el **modelo sugerido** de cada paso del bloque —la línea `**Modelo sugerido**` del
   cuerpo de la *issue*; en los prompts de `planificacion/fase1/`, bajo el título—. Si alguno
   sugiere un modelo más capaz que el de la sesión, lo dice **una sola vez, antes de empezar**,
   y espera decisión: el modelo lo elige el usuario, por coste y disponibilidad. No vuelve a
   interrumpir por este motivo dentro del bloque.
4. Comprueba los prerrequisitos externos del bloque (BD arrancada, corpus entregado,
   credenciales). Si falta alguno, para antes de empezar. Una BD apagada con Docker en
   marcha no cuenta como falta: se levanta antes (§5) y sólo si sigue sin responder se para.
5. Ejecuta el bucle del §2 sobre cada paso, en orden.

---

## 2. Bucle por paso (interno, sin interacción)

Para cada paso del bloque, en este orden:

1. **Leer la *issue* verbatim**. No reinterpretar el alcance ni añadir features
   no pedidas.
2. **RED** — escribir los tests enumerados en la *issue* y verificar que fallan por la
   razón correcta (no por error de import o de fixture).
3. **GREEN** — implementación mínima que los pone en verde.
4. **REFACTOR** — limpieza manteniendo el verde.
5. **Verificaciones de cierre** (todas las que apliquen al paso):
   - Suite del ámbito tocado en verde (`pytest`, `vitest`, `tsc -b`), con el alcance de la fila
     «Al cerrar el prompt» de la tabla de tests de `AGENTS.md`.
   - Migración Alembic **aplicada** (`uv run alembic upgrade <rev>` + `alembic current`).
   - Contrato regenerado si cambió la API (`export_openapi` + `npm run generate:api`).
   - Retirada del legacy según el checklist de `AGENTS.md`: el código se borra del árbol —el
     historial de git es la referencia— y un `grep -r` de referencias devuelve cero.
   - Verificación en navegador si el paso toca UI (§4).
6. **Actualizar el estado** con los cuatro puntos de la regla «al cerrar cada paso» de
   `AGENTS.md` → «Seguimiento del estado del proyecto»: `Closes #N`, retitulado de la *issue* si
   el paso queda a medias, fila arriba de `planificacion/HISTORIAL.md` y fila de `ROADMAP.md` si
   un tema cambia de estado. La *issue* no se cierra al mezclar en `desarrollo`: se cierra
   cuando el código llega a `main`.
7. **Commit** — uno por paso, con las reglas de `AGENTS.md` → «Commits»
   (p. ej. `fix(#265): una subida sin URL no pisa a otra del mismo nombre`). Si el árbol de
   trabajo contiene cambios ajenos al paso, se prepara sólo lo propio: `git add <ruta>` cuando
   el fichero no contiene cambios ajenos, o `git add -p -- <ruta>` cuando se pueden separar, y se
   revisa `git diff --cached` antes de preparar el commit y de nuevo antes de confirmarlo. El
   push no forma parte del paso: lo decide la persona. La razón del commit por paso está en
   `MARCO_DESARROLLO_AGENTICO.md` §5.2.
8. **Siguiente paso**, sin informar.

Los fallos **preexistentes** ajenos al paso —lo son los que cumplen la definición de
`AGENTS.md` → «Cuándo NO interrumpir»— no bloquean el avance: se anotan y se sigue.

---

## 3. Criterios de parada (cuándo SÍ interrumpir a mitad de bloque)

El agente rompe la autonomía **solo** por estas causas:

1. **Operación de riesgo.** Una operación de las tres familias del §6 —sistema operativo,
   borrado fuera de las raíces permitidas, pérdida irreversible de datos o historial— o una de
   las operaciones de git que enumera la causa 1 de `AGENTS.md`. La guarda (§6), cuando está
   instalada, la detecta y produce una petición de permiso; el agente no la fuerza ni busca un
   rodeo, y pide la autorización igualmente cuando nada la intercepta.
2. **Decisión de criterio.** Ambigüedad del plan que llevaría a productos distintos,
   elección de arquitectura que el plan no cierra, o alcance que excede el bloque. Se
   plantea con `AskUserQuestion`, con opciones y recomendación.
3. **Fallo persistente.** Un RED que no llega a GREEN tras intentos razonables, o una
   suite en rojo por causa no atribuible al prompt. El agente **para y reporta con el
   output real**; no marca el prompt como cerrado ni sigue adelante.
4. **Prerrequisito externo ausente.** BD que no responde tras `docker compose up -d` (§5), Docker parado, corpus no
   entregado, credencial o clave que falta.

**No** son causa de parada:

- **Desviaciones entre el plan y el código real.** El agente aplica la interpretación más
  fiel al espíritu del prompt, sin inventar infraestructura que no existe ni añadir
  features no pedidas, lo registra como *"Desviación documentada"* en la fila de
  `planificacion/HISTORIAL.md`, y sigue. Todas las desviaciones se resumen en el informe de cierre.
- Fallos de test preexistentes ya inventariados, con la definición de preexistente de
  `AGENTS.md` → «Cuándo NO interrumpir».
- Dudas de estilo, nombres o estructura interna resolubles con las reglas de `AGENTS.md`.

---

## 4. Verificación de UI: navegador primero, humano al final

### 4.1 Lo que verifica el agente con Chrome

Cuando un prompt toca frontend, el agente **verifica él mismo en el navegador** con la
extensión de Chrome (`mcp__claude-in-chrome__*`), dentro del bloque y sin preguntar:

1. `tabs_context_mcp` para ver el estado del navegador; `tabs_create_mcp` para una pestaña
   nueva (nunca reutiliza pestañas del usuario sin que lo pida).
2. `navigate` a la URL concreta (`http://localhost:5173/...`).
3. `read_page` / `get_page_text` / `find` para comprobar que el contenido esperado está.
4. `computer` y `form_input` para interactuar (login, formularios, navegación).
5. `read_console_messages` y `read_network_requests` para detectar errores que un test
   unitario no ve (peticiones 4xx/5xx, warnings de React, claves i18n sin traducir).
6. `gif_creator` cuando el flujo tiene varios pasos y conviene dejar evidencia revisable.

Reglas duras:

- **No provocar `alert`/`confirm`/`prompt`** del navegador: bloquean la extensión.
- Si el navegador falla o no responde tras 2-3 intentos, no insistir: anotarlo como
  pendiente de verificación humana y seguir con el resto del bloque.
- La verificación en navegador **no sustituye** los tests de Vitest ni los de a11y: los
  complementa.

### 4.2 Lo que se reserva al humano

Se deja para el final del bloque, y **solo** lo imprescindible:

- SSO SAML real contra el IdP institucional y cualquier flujo con credenciales reales.
- Integración con sistemas externos no simulables o no disponibles en local (G400, ENI, APIs UJI).
- Juicio subjetivo: identidad visual, tipografía, tono del texto institucional.
- Accesibilidad con lector de pantalla real.
- Cualquier cosa que implique datos personales reales.

**No necesitan pruebas manuales**: el código exclusivamente backend (tests unitarios y de
integración, servicios, modelos ORM, workers, migraciones de BD, endpoints de API sin UI
asociada); las comprobaciones que ya cubren los tests automáticos; la infraestructura, la
configuración o los scripts sin impacto visual; y todo lo que el agente ya verificó en navegador
(§4.3).

### 4.3 La lista es por bloque, no por prompt

- **Un solo archivo** por bloque: `pruebas_manuales/pruebas_manuales_bloque<NOMBRE>.md`
  (p. ej. `pruebas_manuales_bloqueSEC.md`).
- Contiene **solo** los pasos del §4.2. Todo lo que el agente ya verificó en navegador
  **no se repite** en la lista; se menciona como ya verificado en el informe.
- Si el bloque es exclusivamente backend, **no se genera lista**.
- **Es Markdown**, con las secciones de la plantilla del §7.1: una casilla `- [ ]` por paso,
  y las órdenes —arrancar servicios, sondear `/health`, `alembic current`— en bloques de código
  de bash para copiarlas. Las rutas, relativas a la raíz del repositorio.
- **Por qué no un `.bat`** (lo fue hasta #405): sólo corría en Windows, exigía escribirse en
  cp1252 sin BOM —CMD lee el BOM como parte de la primera orden— y no se podía leer en GitHub.
  La lista sirve en cualquier sistema, se enlaza desde la PR y sus casillas se marcan en ella.
  Los `.bat` de bloques anteriores que se reutilizan se convierten en #406; no se escriben nuevos.
- **Solo lo que no puede automatizarse**: el `curl` de comprobación, el `alembic upgrade head` si
  hay migración, y los pasos en la interfaz. **No levanta Docker ni el servidor** —son pasos
  previos manuales— aunque sí puede comprobar que responden.

---

## 5. Gestión del stack local

El agente **puede**, sin preguntar:

- `docker compose up -d` (o servicios concretos) y `docker compose down` (sin `-v`).
- Arrancar el backend (`uvicorn`) y el frontend (`npm run dev`) en segundo plano, y
  pararlos al terminar.
- Aplicar migraciones y sembrar datos de desarrollo.

El agente **no puede** sin autorización (la guarda lo intercepta):

- `docker compose down -v`, `docker volume rm`, `docker system prune`.
- `alembic downgrade base`, `DROP DATABASE`, `TRUNCATE`.

**BD local que no responde.** Con Docker en marcha, el agente la levanta sin preguntar
(`docker compose up -d postgres`), espera con un plazo acotado a que acepte conexiones en el
host y el puerto configurados y sólo entonces reintenta lo que estaba haciendo —la migración,
la suite—. El arranque completo está en `INSTALACION.md` §3. Si vence el plazo sin poder
conectar, es la causa 4 del §3.

Si Docker no está arrancado, el agente **para y lo pide** — no intenta arrancarlo
él (es una operación de sistema).

---

## 6. Barreras de seguridad (configuración)

| Capa | Fichero | Qué hace |
|---|---|---|
| Guarda de riesgo | `.claude/hooks/guard_operaciones_riesgo.ps1` | Hook `PreToolUse` + `PermissionRequest`. Autoaprueba el trabajo de desarrollo y eleva al humano las tres familias de riesgo. |
| Tests de la guarda | `.claude/hooks/test_guard_operaciones_riesgo.py` | 50 casos que fijan el contrato de la guarda. Ejecutar tras cualquier cambio del `.ps1`. |
| Reglas declarativas | `.claude/settings.json` | `allow` del bucle de desarrollo, `deny` de lo catastrófico, `ask` de lo administrativo. Versionado. |
| Enganche de la guarda | `.claude/settings.local.json` | Registra los dos hooks con rutas absolutas de esta máquina. No versionado. |

Las tres familias que exigen autorización humana:

- **A. Sistema operativo** — particiones, arranque, servicios, registro, cuentas locales,
  firewall, tareas programadas, ACLs, apagado/reinicio, elevación, instalación de
  software, ejecución de código descargado.
- **B. Borrado fuera de las raíces permitidas** — solo se autoborra dentro de
  `%USERPROFILE%\Documents` y del directorio temporal (`-DeleteRoots` lo cambia). Cubre rutas absolutas, rutas
  estilo Unix (`/etc`, `/c/...`) y rutas relativas que escapan con `..`.
- **C. Pérdida irreversible de datos o historial** — `git push --force`,
  `git filter-branch`, `git clean -xdf`, prune/rm de volúmenes Docker, `DROP DATABASE`,
  `TRUNCATE`, `alembic downgrade base`.

**La guarda es una ayuda, no la regla.** Se engancha en `.claude/settings.local.json`, que no se versiona, así que en una copia nueva puede no estar activa. Las tres familias exigen autorización humana aunque nada las intercepte, y también las operaciones de git que enumera la causa 1 de «Cuándo SÍ interrumpir» en `AGENTS.md`, que es donde se mantiene esa lista.

**Al cambiar la guarda**, ejecutar sus tests:

```
uv run python .claude/hooks/test_guard_operaciones_riesgo.py
```

Para desactivar la autonomía temporalmente: `/hooks` y deshabilitar los dos hooks, o
`git revert` del commit que introdujo `.claude/settings.json`.

---

## 7. Informe de cierre de bloque

Al cerrar el bloque, el agente entrega **un solo mensaje** con:

1. **Pasos cerrados** — número de la *issue*, una línea cada uno, y el commit.
2. **Tests** — cifras reales por suite (backend, frontend, a11y, contract) y cualquier
   rojo preexistente que siga ahí.
3. **Migraciones** — revisiones aplicadas y `alembic current`.
4. **Verificado en navegador** — qué flujos comprobó el agente y con qué evidencia
   (texto encontrado, consola limpia, GIF).
5. **Desviaciones documentadas** — qué se apartó del plan y por qué.
6. **Pendiente** — lo que quedó fuera y el motivo.
7. **Pruebas manuales** — el enlace a la lista del bloque y el resumen de sus
   instrucciones, con el formato del §7.1 (Antes de empezar / Abre la lista / Pasos en la
   interfaz / Qué debes ver / Casos límite / Para terminar).
8. **La especificación** — una línea: qué cambió en `../docs/ESPECIFICACIONES.md`, o **por qué no
   cambió nada**. Un bloque puede no tocarla legítimamente —DOM no cambió ninguna garantía, cambió
   dónde se sirven las cosas— pero decirlo es lo que impide saltárselo en silencio. La regla y sus
   cinco disparadores están en `AGENTS.md` → «Seguimiento del estado del proyecto» —dos ejemplos:
   LANG añadió una capacidad, la §5.2, y USR.8 un invariante, el I10—; el aviso
   importante es que **la madurez la mueve el despliegue, no el cierre del bloque**.

Después del informe, el agente **espera**: el siguiente bloque no arranca solo.

### 7.1 Instrucciones para el usuario

Tras escribir la lista, el informe lleva un bloque con instrucciones sencillas, **sin jerga
técnica**, con este formato. Vivía en `AGENTS.md`, que a su vez apuntaba aquí para el
protocolo: la plantilla se usa al cerrar el bloque, así que su sitio es esta sección.

```
## Pruebas manuales — Bloque <NOMBRE>

### Ya verificado por el agente en navegador
- <flujo comprobado + evidencia: URL, texto encontrado, consola limpia>

### Antes de empezar
1. Arranca Docker (Docker Desktop, o el servicio en Linux) y comprueba que está en marcha.
2. <paso concreto adicional, p. ej. "Abre una terminal y ejecuta: docker compose up -d">
3. <si el bloque incluye migración: "Ejecuta en una terminal: cd server; uv run alembic upgrade head">

### Abre la lista
- Abre `pruebas_manuales/pruebas_manuales_bloque<NOMBRE>.md`, en GitHub o en tu editor.
- Sigue los pasos en orden y marca cada casilla al comprobarla; lo que falle, anótalo debajo.

### Pasos en la interfaz
1. <acción concreta en el frontend: URL exacta, qué hacer, qué debe pasar>
2. <siguiente acción>

### Qué debes ver
- <resultado visual o de comportamiento esperado, con URL, texto o dato concreto>

### Casos límite
- [ ] <escenario edge case + resultado esperado>

### Para terminar
- <cómo detener los servicios si es necesario>
```

Las instrucciones deben ser **accionables y específicas**: rutas reales, valores de ejemplo, resultados esperados. No sirve "comprobar que funciona".

