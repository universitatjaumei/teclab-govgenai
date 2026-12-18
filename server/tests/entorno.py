"""El bash con el que los tests ejecutan los guiones de `scripts/` (#423).

**Por qué no basta `"bash"` ni `shutil.which("bash")`.** En Windows ambos buscan antes en
`System32` y encuentran `C:\\Windows\\System32\\bash.exe`, el lanzador de WSL, aunque la suite se
lance desde Git Bash. Ese bash no ve las rutas `C:/…` y rompe los tests que ejecutan un guion.

**Sin reserva silenciosa.** Si no se encuentra un bash válido, el error dice qué instalar o qué
variable definir; volver a `PATH` reintroduciría el bash de WSL sin avisar.
"""
from __future__ import annotations

import functools
import os
import shutil
import subprocess
import sys
from pathlib import Path

_AYUDA = "instala Git for Windows o define GOVGENAI_BASH con la ruta de un bash"


@functools.cache
def bash_del_proyecto() -> str:
    """Ruta del bash con el que se lanzan los guiones, resuelta en este orden:

    1. `GOVGENAI_BASH`, si está definida: es la vía de escape, no el camino normal.
    2. En Windows, `<raíz de Git>/bin/bash.exe`, con la raíz deducida de `git --exec-path` (tres
       niveles por encima de `git-core`). Nunca `System32` ni el `PATH`. **`bin/` y no `usr/bin/`**:
       `bin/bash.exe` es un lanzador que deja el `PATH` completo con las herramientas de Git
       (`dirname`, `mkdir`…), también al lanzar desde PowerShell; `usr/bin/bash.exe` no las
       encuentra (medido: 10 rojos en `test_env_generator.py` desde PowerShell). A cambio antepone
       `/ucrt64/bin` al `PATH` del hijo: un test que necesite un `curl` o un `docker` falsos por
       delante debe fijarlo dentro de bash (ver `test_la_vigilancia_no_deja_el_token_a_la_vista.py`).
    3. En Linux y WSL, el `bash` del `PATH`.
    """
    escape = os.environ.get("GOVGENAI_BASH")
    if escape:
        if not Path(escape).is_file():
            raise RuntimeError(f"GOVGENAI_BASH apunta a un fichero que no existe: {escape}")
        return str(Path(escape).resolve())

    if sys.platform == "win32":
        try:
            salida = subprocess.run(
                ["git", "--exec-path"], capture_output=True, text=True, timeout=30, check=False
            ).stdout.strip()
        except FileNotFoundError as exc:
            raise RuntimeError(f"no se encontró Git: {_AYUDA}") from exc
        bash = Path(salida).parents[2] / "bin" / "bash.exe" if salida else None
        if bash is None or not bash.is_file():
            raise RuntimeError(f"no se encontró el bash de Git: {_AYUDA}")
        return str(bash)

    encontrado = shutil.which("bash")
    if encontrado is None:
        raise RuntimeError(f"no se encontró bash en el PATH: {_AYUDA}")
    return encontrado
