"""#424: el repositorio declara su entorno en lugar de dar por hechas cosas del equipo.

Cinco cosas que cada equipo resolvía a su manera y que ahora declara el repositorio:
finales de línea (`.gitattributes`), permiso de ejecución de los `.sh`, versión de Node
(`.nvmrc`, `engines`, `engine-strict`), ausencia de rutas de un equipo concreto en ficheros
versionados y terminal por omisión de VS Code en Windows.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=RAIZ, capture_output=True, text=True, check=True
    ).stdout


def test_gitattributes_fija_lf_y_deja_crlf_solo_a_bat_y_ps1() -> None:
    lineas = {
        " ".join(linea.split())
        for linea in (RAIZ / ".gitattributes").read_text(encoding="utf-8").splitlines()
        if linea.strip() and not linea.lstrip().startswith("#")
    }
    assert "* text=auto eol=lf" in lineas
    assert "*.bat text eol=crlf" in lineas
    assert "*.ps1 text eol=crlf" in lineas
    assert "planificacion/HISTORIAL.md merge=union" in lineas


def test_los_scripts_de_shell_se_versionan_con_permiso_de_ejecucion() -> None:
    sin_permiso = [
        linea.split("\t", 1)[1]
        for linea in _git("ls-files", "-s", "--", "*.sh").splitlines()
        if not linea.startswith("100755")
    ]
    assert sin_permiso == [], f"Sin permiso de ejecución en el índice: {sin_permiso}"
