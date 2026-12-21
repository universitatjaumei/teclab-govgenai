"""#424: el repositorio declara su entorno en lugar de dar por hechas cosas del equipo.

Cinco cosas que cada equipo resolvía a su manera y que ahora declara el repositorio:
finales de línea (`.gitattributes`), permiso de ejecución de los `.sh`, versión de Node
(`.nvmrc`, `engines`, `engine-strict`), ausencia de rutas de un equipo concreto en ficheros
versionados y terminal por omisión de VS Code en Windows.
"""

from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]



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
