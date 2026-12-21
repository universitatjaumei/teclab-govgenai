"""#425 (S1): `setup.sh --skip-stack` no llama a `python` a secas.

Fuera de un entorno virtual activado, `python -m alembic` falla. Con `uv run --project server` el
intérprete y las dependencias salen del proyecto, también desde una terminal recién abierta.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from server.tests.entorno import bash_del_proyecto

RAIZ = Path(__file__).resolve().parents[3]
SETUP = RAIZ / "scripts" / "setup.sh"


def _plan_skip_stack() -> str:
    resultado = subprocess.run(
        [
            bash_del_proyecto(),
            str(SETUP),
            "--dry-run",
            "--skip-checks",
            "--skip-stack",
            "--non-interactive",
        ],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        timeout=60,
        env={
            **os.environ,
            "SUPERADMIN_EMAIL": "a@example.org",
            "SUPERADMIN_PASSWORD": "x",
        },
        check=False,
    )
    assert resultado.returncode == 0, resultado.stderr
    return resultado.stdout


def test_las_migraciones_y_el_sembrado_se_lanzan_con_uv_run() -> None:
    plan = _plan_skip_stack()
    lineas = [linea for linea in plan.splitlines() if "DRY-RUN" in linea]
    for orden in ("alembic upgrade head", "server.app.scripts.bootstrap"):
        assert any(
            "uv run --project" in linea and orden in linea for linea in lineas
        ), orden


def test_ninguna_orden_llama_a_python_a_secas() -> None:
    lineas = [linea for linea in _plan_skip_stack().splitlines() if "DRY-RUN" in linea]
    a_secas = [
        linea for linea in lineas if "python " in linea and "uv run" not in linea
    ]
    assert a_secas == []
