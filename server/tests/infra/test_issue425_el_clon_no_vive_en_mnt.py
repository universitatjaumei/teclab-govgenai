"""#425: en WSL el clon tiene que estar en `~/`, no en `/mnt/…`.

Un clon en `/mnt/c` mezcla los dos entornos: CRLF, `node_modules` y `.venv` de otro sistema, entre
5 y 10 veces más lento y sin recarga en caliente. `scripts/comprobar_entorno.sh clon` lo detecta y
`generate_env.sh` se detiene antes de escribir nada.

Los casos se ejercen pasando la ruta y `WSL_DISTRO_NAME` al guion: un test no puede situar el clon
en `/mnt` ni depender de que la suite corra dentro de WSL.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from server.tests.entorno import bash_del_proyecto

RAIZ = Path(__file__).resolve().parents[3]
COMPROBAR = RAIZ / "scripts" / "comprobar_entorno.sh"
GENERATE_ENV = RAIZ / "scripts" / "generate_env.sh"


def _clon(ruta: str, *, wsl: bool) -> subprocess.CompletedProcess[str]:
    entorno = {k: v for k, v in os.environ.items() if k != "WSL_DISTRO_NAME"}
    if wsl:
        entorno["WSL_DISTRO_NAME"] = "Ubuntu"
    return subprocess.run(
        [bash_del_proyecto(), str(COMPROBAR), "clon", ruta],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        timeout=60,
        env=entorno,
        check=False,
    )


@pytest.mark.parametrize(
    "ruta", ["/mnt/c/Users/x/teclab-govgenai", "/mnt/d/proyectos/repo"]
)
def test_en_wsl_un_clon_bajo_mnt_se_rechaza_y_se_explica(ruta: str) -> None:
    resultado = _clon(ruta, wsl=True)
    assert resultado.returncode != 0
    mensaje = resultado.stderr + resultado.stdout
    assert "/mnt/" in mensaje
    assert "~/" in mensaje


@pytest.mark.parametrize("ruta", ["/home/ana/teclab-govgenai", "/mnt", "/mntx/repo"])
def test_en_wsl_un_clon_fuera_de_mnt_se_acepta(ruta: str) -> None:
    assert _clon(ruta, wsl=True).returncode == 0


def test_fuera_de_wsl_mnt_no_es_un_problema() -> None:
    """En un Linux nativo, `/mnt/disco` es un montaje corriente."""
    assert _clon("/mnt/disco/repo", wsl=False).returncode == 0


def test_generate_env_comprueba_el_clon_antes_de_escribir_nada() -> None:
    guion = GENERATE_ENV.read_text(encoding="utf-8")
    llamada = guion.index("comprobar_entorno.sh")
    assert "clon" in guion[llamada : llamada + 80]
    assert llamada < guion.index('mkdir -p "$OUTPUT_DIR')
