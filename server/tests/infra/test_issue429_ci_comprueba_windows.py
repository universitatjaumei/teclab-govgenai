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


def _pasos_que_ejecutan(trabajo: dict) -> str:
    return "\n".join(p["run"] for p in trabajo["steps"] if "run" in p)


def _tests_del_paso_de_pytest(trabajo: dict) -> list[str]:
    """Las rutas que `uv run pytest` recibe como argumento; un comentario no cuenta."""
    ordenes = [
        linea
        for paso in trabajo["steps"]
        for linea in paso.get("run", "").replace("\\\n", "").splitlines()
        if re.match(r"^\s*uv\s+run\s+pytest(?:\s|$)", linea)
    ]
    assert len(ordenes) == 1, "debe haber una única invocación de pytest"
    return [
        argumento
        for argumento in shlex.split(ordenes[0], comments=True)[3:]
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
    ordenes = _pasos_que_ejecutan(trabajo)
    assert "scripts/generate_env.sh" in ordenes
    assert "uv sync --locked" in ordenes


def test_ejecuta_el_frontend(trabajo) -> None:
    ordenes = _pasos_que_ejecutan(trabajo)
    assert re.search(r"npm ci", ordenes)
    assert re.search(r"npm test", ordenes)


def test_pytest_va_con_n0_como_en_el_resto_de_ci(trabajo) -> None:
    orden = next(p["run"] for p in trabajo["steps"] if "pytest" in p.get("run", ""))
    assert re.search(r"(^|\s)-n\s?0(\s|$)", orden)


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
