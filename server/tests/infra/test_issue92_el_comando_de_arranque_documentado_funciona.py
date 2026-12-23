"""El comando de arranque que documentan README e INSTALACION es el que arranca de verdad.

**El fallo (issue #92).** Los dos decían, desde `server/`:

    uv run uvicorn app.main:app --port 8000

y eso **no arranca**: `ModuleNotFoundError: No module named 'server'`. La aplicación importa
`server.app.*` en absoluto, así que necesita la raíz del repositorio en el camino de importación,
y desde `server/` la raíz no está. Medido: desde la raíz con `--project server` importa; desde
`server/`, no.

Es la primera instrucción que ejecuta quien clona el repositorio. Con el repositorio abierto eso
es cualquiera, y se encuentra un error en el primer paso sin pista de que la causa es el
directorio desde el que ejecuta.

**Por qué el comando documentado tiene que ser el de la imagen.** Dos formas de arrancar la misma
aplicación es cómo una se queda atrás sin que nadie lo note — que es literalmente lo que pasó: el
`Dockerfile` arranca `server.app.main:app` desde la raíz con `PYTHONPATH=/app` y funciona, y la
copia escrita a mano en dos documentos se quedó con la forma vieja.

Así que lo que este fichero cruza no es «el comando es correcto» —eso exigiría arrancarlo— sino
**que el módulo que dicen los documentos es el mismo que el de la imagen**, que es el dato que
divergió.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
DOCKERFILE = RAIZ / "Dockerfile"
DOCUMENTOS = (RAIZ / "README.md", RAIZ / "docs" / "INSTALACION.md")

#: Cualquier invocación de uvicorn escrita en un documento, con su ruta de módulo.
_ARRANQUE = re.compile(r"uvicorn\s+([\w.]+:\w+)")


def _modulo_del_dockerfile() -> str:
    """La ruta de módulo del `CMD`, que es la que arranca en producción."""
    texto = DOCKERFILE.read_text(encoding="utf-8")
    encontrado = re.search(r'CMD\s*\[\s*"uvicorn"\s*,\s*"([\w.]+:\w+)"', texto)
    assert encontrado, "no encuentro el `CMD` de uvicorn en el `Dockerfile`"
    return encontrado.group(1)


def _arranques_documentados() -> list[tuple[str, str]]:
    """`(documento, módulo)` de cada invocación de uvicorn escrita en la documentación."""
    salida: list[tuple[str, str]] = []
    for doc in DOCUMENTOS:
        for modulo in _ARRANQUE.findall(doc.read_text(encoding="utf-8")):
            salida.append((doc.name, modulo))
    return salida


def _arranques_desde_server(lineas: list[str]) -> list[tuple[int, str]]:
    """`(número de línea, directorio)` de cada `uvicorn` lanzado desde `server/`.

    Dentro de cada bloque de código, el último `cd` suelto antes del `uvicorn` manda. Un
    `(cd dir && …)` cambia de directorio sólo dentro de su subshell: no arrastra a las líneas
    siguientes, pero sí cuenta en la suya, y `(cd server && uvicorn …)` es el defecto de #92.
    """
    encontrados: list[tuple[int, str]] = []
    directorio = ""
    dentro = False
    pendiente = ""
    inicio = 0
    for numero, fisica in enumerate(lineas, 1):
        if fisica.strip().startswith("```"):
            dentro = not dentro
            directorio = ""
            pendiente = ""
            continue
        if not dentro:
            continue
        # Una orden partida con `\` o que acaba en `&&`, `||` o `|` sigue en la línea siguiente.
        if re.search(r"(\\|&&|\|\||\|)\s*$", fisica):
            inicio = inicio if pendiente else numero
            pendiente += re.sub(r"\\\s*$", " ", fisica) + " "
            continue
        linea = pendiente + fisica
        numero = inicio if pendiente else numero
        pendiente = ""
        cd = re.search(r"\bcd\s+(\S+)", linea)
        subshell = linea.lstrip().startswith("(")
        if cd and not subshell:
            directorio = cd.group(1)
        efectivo = cd.group(1) if cd and subshell else directorio
        if "uvicorn" in linea and efectivo.startswith("server"):
            encontrados.append((numero, efectivo))
    return encontrados


@pytest.mark.parametrize(
    ("bloque", "culpables"),
    [
        ("(cd server && uv run uvicorn server.app.main:app)", 1),
        ("(cd server && \\\n  uv run uvicorn server.app.main:app --reload)", 1),
        ("(cd server &&\n  uv run uvicorn server.app.main:app --reload)", 1),
        ("uv run --project server \\\n  uvicorn server.app.main:app", 0),
        ("cd server\nuv run uvicorn server.app.main:app", 1),
        ("(cd server && uv run alembic upgrade head)\nuv run uvicorn server.app.main:app", 0),
        ("(cd frontend && npm test)\nuv run --project server uvicorn server.app.main:app", 0),
        ("uv run --project server uvicorn server.app.main:app", 0),
    ],
)
def test_el_detector_de_arranques_desde_server_distingue_los_subshells(
    bloque: str, culpables: int
) -> None:
    lineas = ["```bash", *bloque.splitlines(), "```"]
    assert len(_arranques_desde_server(lineas)) == culpables


def test_el_medidor_encuentra_los_dos_lados() -> None:
    """Un guardarraíl que no encuentra comandos pasa en verde sin comprobar nada."""
    assert _modulo_del_dockerfile()
    # Desde #409 el arranque está escrito una sola vez, en INSTALACION.md; README y server/README
    # sólo enlazan, y lo vigila test_issue409_instalacion_unica_fuente.py.
    assert len(_arranques_documentados()) >= 1, (
        f"no veo ninguna invocación de uvicorn en la documentación: {_arranques_documentados()}"
    )


def test_la_documentacion_arranca_el_mismo_modulo_que_la_imagen() -> None:
    """El cruce que faltaba, y que habría cazado esto el día que se escribió."""
    de_la_imagen = _modulo_del_dockerfile()
    discrepan = [
        f"{doc} dice «{modulo}»"
        for doc, modulo in _arranques_documentados()
        if modulo != de_la_imagen
    ]
    assert discrepan == [], (
        f"la imagen arranca «{de_la_imagen}» y la documentación dice otra cosa:\n  "
        + "\n  ".join(discrepan)
        + "\n\nDos formas de arrancar la misma aplicación es cómo una se queda atrás. El "
        "comando documentado tiene que ser el de la imagen."
    )


def test_ningun_documento_arranca_desde_server() -> None:
    """La otra mitad del defecto: el módulo correcto **desde el directorio equivocado**.

    `server.app.main:app` ejecutado desde `server/` falla igual, porque lo que falta es la raíz
    en el camino de importación. Así que no basta con que el módulo cuadre: el bloque tiene que
    ejecutarse desde la raíz.
    """
    culpables = [
        f"{doc.name}:{numero} arranca desde «{directorio}»"
        for doc in DOCUMENTOS
        for numero, directorio in _arranques_desde_server(
            doc.read_text(encoding="utf-8").splitlines()
        )
    ]
    assert culpables == [], (
        "hay un arranque de uvicorn dentro de un bloque que se ha movido a `server/`:\n  "
        + "\n  ".join(culpables)
        + "\n\nDesde ahí la raíz no está en el camino de importación y falla con "
        "`ModuleNotFoundError: No module named 'server'`."
    )
