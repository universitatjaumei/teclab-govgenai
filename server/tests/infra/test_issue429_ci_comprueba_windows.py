"""#429: CI comprueba Windows, para que lo arreglado en el hito siga arreglado.

Los diez `runs-on` de los flujos eran `ubuntu-latest`: nada impedía que volviera a entrar un test
o un guion que sólo funciona en Linux, y que funcionara en Windows dependía de que alguien lo
probara a mano. El trabajo `entorno-windows` ejecuta, en `windows-latest` y con Git Bash, el
camino de instalación **salvo lo que necesita Postgres** (los *service containers* sólo existen
en runners Linux, y esa suite ya corre allí).

Estos tests leen el flujo; no lo ejecutan. Vigilan lo que se rompe en silencio: que el trabajo
siga ahí, que siga en Git Bash, y sobre todo **que su lista de tests no quede atrás** cuando
aparezca un test nuevo que lance una shell (la causa de los rojos de `bash` → WSL).
"""

from __future__ import annotations

import ast
import re
import shlex
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[3]
CI = RAIZ / ".github" / "workflows" / "ci.yml"
TESTS = RAIZ / "server" / "tests"

def _lanza_una_shell(codigo: str | bytes) -> bool:
    """Un test «lanza una shell» si importa o usa `bash_del_proyecto` (el bash de Git).

    Se lee el árbol sintáctico, no el texto: así valen las importaciones partidas en varias
    líneas, los alias y el acceso por módulo (`entorno.bash_del_proyecto()`), y no cuentan los
    comentarios ni las cadenas.
    """
    for nodo in ast.walk(ast.parse(codigo)):
        if isinstance(nodo, ast.ImportFrom) and any(
            a.name == "bash_del_proyecto" for a in nodo.names
        ):
            return True
        if isinstance(nodo, ast.Attribute) and nodo.attr == "bash_del_proyecto":
            return True
    return False


#: Los que el hito nombra aparte de «los que usan `bash_del_proyecto()`»: aper22 y aper26 ya lo
#: usan; el de la higiene y el del token del guion (agu5) se piden por su nombre.
NOMBRADOS = (
    "tests/infra/test_suite_hygiene.py",
    "tests/modules/agentes/test_agu5_token_del_guion.py",
)


@pytest.fixture(scope="module")
def trabajo() -> dict:
    flujo = yaml.safe_load(CI.read_text(encoding="utf-8"))
    assert "entorno-windows" in flujo["jobs"], (
        "falta el trabajo entorno-windows en ci.yml"
    )
    return flujo["jobs"]["entorno-windows"]


def _palabras(linea: str) -> list[str]:
    """Las palabras de una línea como las separa bash: un `#` sólo abre comentario al inicio de palabra.

    `shlex` con `comments=True` corta también en un `#` dentro de una palabra (`x#y`), cosa
    que bash no hace. Una línea con comillas sin cerrar (parte de una cadena multilínea o de un
    *heredoc*) no se puede trocear: se deja por espacios, que basta para buscar un fragmento, y
    sólo la invocación de pytest exige leerse bien.
    """
    lexico = shlex.shlex(linea, posix=True)
    lexico.whitespace_split = True
    lexico.commenters = ""
    try:
        palabras = list(lexico)
    except ValueError:
        palabras = linea.split()
    for i, palabra in enumerate(palabras):
        if palabra.startswith("#"):
            return palabras[:i]
    return palabras


def _ordenes_que_se_ejecutan(trabajo: dict) -> list[str]:
    """Las órdenes de los pasos `run:` tal como las lee bash: sin comentarios ni continuaciones.

    Todo aserto sobre lo que el trabajo ejecuta parte de aquí, no del texto en bruto del bloque:
    un `# npm test` o un `-n auto  # antes -n0` no deben dar por buena una orden que no corre.
    """
    ordenes = []
    for paso in trabajo["steps"]:
        for linea in paso.get("run", "").replace("\\\n", "").splitlines():
            palabras = _palabras(linea)
            if palabras:
                ordenes.append(" ".join(palabras))
    return ordenes


def _se_ejecuta(trabajo: dict, fragmento: str) -> bool:
    return any(fragmento in orden for orden in _ordenes_que_se_ejecutan(trabajo))


def _argumentos_de_pytest(trabajo: dict) -> list[str]:
    ordenes = [
        orden.split()
        for orden in _ordenes_que_se_ejecutan(trabajo)
        if re.match(r"uv run pytest(\s|$)", orden)
    ]
    assert len(ordenes) == 1, "debe haber una única invocación de pytest"
    return ordenes[0][3:]


def _pytest_va_con_n0(trabajo: dict) -> bool:
    argumentos = _argumentos_de_pytest(trabajo)
    pares = list(zip(argumentos, argumentos[1:], strict=False))
    return "-n0" in argumentos or ("-n", "0") in pares


def _opciones_que_excluyen(trabajo: dict) -> list[str]:
    """Opciones de pytest que dejan tests fuera: sus rutas figurarían en la lista sin correr."""
    return [
        argumento
        for argumento in _argumentos_de_pytest(trabajo)
        if re.match(r"(--ignore|--deselect|-k|-m)(=|$)", argumento)
    ]


def _lo_que_tapa_un_fallo(trabajo: dict) -> list[str]:
    """Lo que dejaría el trabajo en verde sin pasar los tests: `continue-on-error`, un `||` o un `if`."""
    tapan = []
    if "if" in trabajo:
        tapan.append("condición `if` en el trabajo: puede quedar omitido, y omitido cuenta como verde")
    tapan += [
        f"condición `if` en el paso {paso.get('name', paso.get('run', '?'))!r}"
        for paso in trabajo["steps"]
        if "if" in paso
    ]
    if trabajo.get("continue-on-error"):
        tapan.append("continue-on-error en el trabajo")
    tapan += [
        f"continue-on-error en el paso {paso.get('name', paso.get('run', '?'))!r}"
        for paso in trabajo["steps"]
        if paso.get("continue-on-error")
    ]
    tapan += [
        f"`||` en {orden!r}"
        for orden in _ordenes_que_se_ejecutan(trabajo)
        if re.search(r"(^|\s)\|\|(\s|$)", orden)
    ]
    return tapan


def _tests_del_paso_de_pytest(trabajo: dict) -> list[str]:
    """Las rutas que `uv run pytest` recibe como argumento; un comentario no cuenta."""
    return [
        argumento
        for argumento in _argumentos_de_pytest(trabajo)
        if re.fullmatch(r"tests/[\w/.\-]+\.py", argumento)
    ]


def _tests_que_lanzan_una_shell() -> set[str]:
    return {
        f.relative_to(RAIZ / "server").as_posix()
        for f in TESTS.rglob("test_*.py")
        if _lanza_una_shell(f.read_bytes())
    }


def test_corre_en_windows_con_git_bash(trabajo) -> None:
    assert trabajo["runs-on"] == "windows-latest"
    assert trabajo["defaults"]["run"]["shell"] == "bash"


def test_no_necesita_postgres_ni_espera_a_otros_trabajos(trabajo) -> None:
    """Los service containers no existen en Windows; y corre en paralelo con el resto."""
    assert "services" not in trabajo
    assert "needs" not in trabajo


def test_tiene_un_techo_de_tiempo(trabajo) -> None:
    assert "timeout-minutes" in trabajo


def test_prepara_uv_y_node_como_el_resto_del_repositorio(trabajo) -> None:
    usos = " ".join(p.get("uses", "") for p in trabajo["steps"])
    assert "actions/checkout@" in usos
    assert "astral-sh/setup-uv@" in usos
    node = next(p for p in trabajo["steps"] if "setup-node" in p.get("uses", ""))
    assert node["with"]["node-version-file"] == ".nvmrc"


def test_genera_el_env_e_instala_con_el_lock(trabajo) -> None:
    assert _se_ejecuta(trabajo, "scripts/generate_env.sh")
    assert _se_ejecuta(trabajo, "uv sync --locked")


def test_ejecuta_el_frontend(trabajo) -> None:
    assert _se_ejecuta(trabajo, "npm ci")
    assert _se_ejecuta(trabajo, "npm test")


def test_pytest_va_con_n0_como_en_el_resto_de_ci(trabajo) -> None:
    assert _pytest_va_con_n0(trabajo)


def test_un_fallo_de_los_tests_pone_el_trabajo_en_rojo(trabajo) -> None:
    assert _lo_que_tapa_un_fallo(trabajo) == []


def test_pytest_ejecuta_toda_la_lista_sin_excluir_nada(trabajo) -> None:
    assert _opciones_que_excluyen(trabajo) == []


def test_los_tests_nombrados_estan_y_existen(trabajo) -> None:
    lista = _tests_del_paso_de_pytest(trabajo)
    for nombrado in NOMBRADOS:
        assert nombrado in lista, f"falta {nombrado} en el paso de pytest de Windows"
    for ruta in lista:
        assert (RAIZ / "server" / ruta).is_file(), f"{ruta} no existe"


def test_estan_todos_los_tests_que_lanzan_una_shell(trabajo) -> None:
    """Un test nuevo con `bash_del_proyecto()` que no entra aquí es justo el hueco que se cierra."""
    lista = set(_tests_del_paso_de_pytest(trabajo))
    faltan = sorted(_tests_que_lanzan_una_shell() - lista)
    assert faltan == [], (
        f"los usan bash_del_proyecto() y no corren en Windows: {faltan}"
    )


def test_la_documentacion_dice_que_windows_se_comprueba_en_ci() -> None:
    texto = "\n".join(
        (RAIZ / ruta).read_text(encoding="utf-8")
        for ruta in ("docs/INSTALACION.md", "CONTRIBUTING.md")
    )
    assert "entorno-windows" in texto


@pytest.mark.parametrize(
    "codigo",
    [
        "from server.tests.entorno import bash_del_proyecto\n",
        "from server.tests.entorno import (\n    otra,\n    bash_del_proyecto,\n)\n",
        "from server.tests.entorno import bash_del_proyecto as bash\n",
        "from server.tests import entorno\nentorno.bash_del_proyecto()\n",
        "import server.tests.entorno as e\ne.bash_del_proyecto()\n",
    ],
)
def test_el_detector_ve_todas_las_formas_de_usar_la_shell(codigo) -> None:
    assert _lanza_una_shell(codigo)


@pytest.mark.parametrize(
    "codigo",
    [
        "# from server.tests.entorno import bash_del_proyecto\n",
        'TEXTO = "bash_del_proyecto()"\n',
        "from server.tests.entorno import otra\n",
    ],
)
def test_el_detector_ignora_comentarios_y_cadenas(codigo) -> None:
    assert not _lanza_una_shell(codigo)


def test_las_rutas_de_pytest_ignoran_los_comentarios() -> None:
    paso = {
        "steps": [
            {
                "run": (
                    "uv run pytest -n0 \\\n"
                    "  tests/a.py \\\n"
                    "  tests/c.py  # tests/b.py\n"
                    "# uv run pytest tests/d.py\n"
                )
            }
        ]
    }
    assert _tests_del_paso_de_pytest(paso) == ["tests/a.py", "tests/c.py"]


def _trabajo_con(*bloques: str) -> dict:
    return {"steps": [{"run": b} for b in bloques]}


@pytest.mark.parametrize(
    "bloque",
    [
        "uv run pytest -n auto  # antes -n0\n",
        "uv run pytest -n auto \\\n  tests/a.py  # -n0\n",
        "# uv run pytest -n0 tests/a.py\nuv run pytest tests/a.py\n",
    ],
)
def test_el_n0_no_se_lee_de_un_comentario(bloque) -> None:
    assert not _pytest_va_con_n0(_trabajo_con(bloque))


@pytest.mark.parametrize(
    "bloque", ["uv run pytest -n0 tests/a.py\n", "uv run pytest -n 0 tests/a.py\n"]
)
def test_el_n0_se_reconoce_en_las_dos_formas(bloque) -> None:
    assert _pytest_va_con_n0(_trabajo_con(bloque))


def test_las_ordenes_ignoran_los_comentarios() -> None:
    trabajo = _trabajo_con(
        "# uv sync --locked\nnpm ci  # npm test\ncd frontend && npm run generate:api\n"
    )
    ordenes = _ordenes_que_se_ejecutan(trabajo)
    assert "npm ci" in ordenes
    assert "uv sync --locked" not in ordenes
    assert "npm test" not in ordenes


@pytest.mark.parametrize(
    "opcion",
    ["--ignore tests/b.py", "--ignore=tests/b.py", "--deselect tests/b.py::t", "-k algo", "-m algo"],
)
def test_pytest_no_se_salta_tests_con_opciones_de_exclusion(opcion) -> None:
    trabajo = _trabajo_con(f"uv run pytest -n0 tests/a.py {opcion}\n")
    assert _opciones_que_excluyen(trabajo) != []


def test_pytest_sin_exclusiones_no_se_marca() -> None:
    assert _opciones_que_excluyen(_trabajo_con("uv run pytest -n0 --no-cov -v tests/a.py\n")) == []


@pytest.mark.parametrize(
    "trabajo",
    [
        {"continue-on-error": True, "steps": [{"run": "uv run pytest -n0 tests/a.py"}]},
        {"steps": [{"continue-on-error": True, "run": "npm test"}]},
        {"steps": [{"run": "uv run pytest -n0 tests/a.py || true"}]},
        {"steps": [{"run": "npm test ||\n  echo ignorado"}]},
        {"if": "false", "steps": [{"run": "uv run pytest -n0 tests/a.py"}]},
        {"steps": [{"if": "github.event_name == 'push'", "run": "uv run pytest -n0 tests/a.py"}]},
    ],
)
def test_se_detecta_lo_que_tapa_un_fallo(trabajo) -> None:
    assert _lo_que_tapa_un_fallo(trabajo) != []


def test_un_trabajo_limpio_no_se_marca() -> None:
    trabajo = {"steps": [{"run": "uv run pytest -n0 tests/a.py && npm test"}]}
    assert _lo_que_tapa_un_fallo(trabajo) == []


def test_una_comilla_suelta_en_otro_paso_no_tumba_la_lectura() -> None:
    trabajo = _trabajo_con("echo \"it's\" > f\ncat <<EOF\nno cierra '\nEOF\nnpm test\n")
    assert _se_ejecuta(trabajo, "npm test")


def test_una_almohadilla_dentro_de_una_palabra_no_es_un_comentario() -> None:
    trabajo = _trabajo_con("uv run pytest -n0 --rootdir=x#y tests/b.py\n")
    assert _tests_del_paso_de_pytest(trabajo) == ["tests/b.py"]
