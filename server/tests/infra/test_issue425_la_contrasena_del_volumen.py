"""#425: si la contraseña del `.env` no es la del volumen de Postgres, se explica, y no se borra nada.

Postgres sólo fija la contraseña al crear el volumen, y los volúmenes de Compose tienen nombre fijo:
quien haya hecho antes un `docker compose up` sin `.env`, o repita `generate_env.sh --force`, acaba
con `password authentication failed` en `alembic upgrade head`, sin pista. Y un clon de Windows y
otro de WSL comparten el mismo volumen.

**Cómo se comprueba.** Con un cliente que entra por TCP y con contraseña: un `psql` dentro del
propio contenedor de Postgres entra por conexión local de confianza y acepta cualquier contraseña,
así que no vale. El guion lanza un contenedor efímero en la red del contenedor de Postgres.

Los tests ejecutan el guion de verdad con un `docker` falso delante en el `PATH`, que registra cada
llamada. Así se comprueba, sin Docker y sin tocar ningún volumen, **qué órdenes se lanzan y cuáles
no**.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from server.tests.entorno import bash_del_proyecto

RAIZ = Path(__file__).resolve().parents[3]
COMPROBAR = RAIZ / "scripts" / "comprobar_entorno.sh"
CLAVE = "clave-del-env-no-debe-salir-2468"

_DOCKER_FALSO = r"""#!/usr/bin/env bash
printf '%s\n' "$*" >> "$REGISTRO"
case "$1" in
  compose)
    case "$*" in
      *" ps -q "*) [ -n "$SIN_CONTENEDOR" ] || printf 'cid123\n' ;;
      *" up "*) exit "${FALLA_UP:-0}" ;;
    esac
    exit 0 ;;
  inspect)
    case "$*" in
      *Networks*) printf 'red_default \n' ;;
      *Config.Image*) printf 'pgvector/pgvector:0.8.7-pg16\n' ;;
      *Mounts*) printf 'volumen_postgres_data\n' ;;
    esac
    exit 0 ;;
  run)
    case "$RESULTADO" in
      ok) printf '1\n'; exit 0 ;;
      clave_mala)
        printf 'psql: error: connection to server at "postgres" (172.18.0.2), port 5432 failed: FATAL:  password authentication failed for user "govgenai"\n' >&2
        exit 2 ;;
      *) printf 'psql: error: could not translate host name "postgres" to address\n' >&2; exit 2 ;;
    esac ;;
esac
exit 0
"""


@pytest.fixture
def entorno(tmp_path: Path) -> dict[str, Path]:
    carpeta = tmp_path / "bin"
    carpeta.mkdir()
    falso = carpeta / "docker"
    falso.write_bytes(_DOCKER_FALSO.encode("utf-8"))
    falso.chmod(0o755)
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"POSTGRES_USER=govgenai\nPOSTGRES_PASSWORD={CLAVE}\n", encoding="utf-8"
    )
    return {"bin": carpeta, "env": env_file, "registro": tmp_path / "registro.txt"}


def _comprobar(
    entorno: dict[str, Path], *, resultado: str, sin_contenedor: bool = False
):
    variables = {
        **os.environ,
        "REGISTRO": str(entorno["registro"]),
        "RESULTADO": resultado,
        "SIN_CONTENEDOR": "1" if sin_contenedor else "",
    }
    ejecucion = subprocess.run(
        [
            bash_del_proyecto(),
            "-c",
            # Los falsos se anteponen al PATH dentro de bash: el lanzador de Git for Windows pone
            # `/ucrt64/bin` por delante del PATH heredado (ver `server/tests/entorno.py`).
            'p=$(cygpath -u "$1" 2>/dev/null || printf %s "$1"); shift; PATH="$p:$PATH" exec "$BASH" "$@"',
            "_",
            str(entorno["bin"]),
            COMPROBAR.as_posix(),
            "contrasena",
            "--env-file",
            str(entorno["env"]),
        ],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        timeout=60,
        env=variables,
        check=False,
    )
    registro = entorno["registro"]
    llamadas = (
        registro.read_text(encoding="utf-8").splitlines() if registro.exists() else []
    )
    return ejecucion, llamadas


def test_con_la_contrasena_correcta_sale_bien(entorno) -> None:
    ejecucion, _ = _comprobar(entorno, resultado="ok")
    assert ejecucion.returncode == 0, ejecucion.stderr


def test_la_comprobacion_entra_por_tcp_desde_un_contenedor_efimero(entorno) -> None:
    """Sanidad del medidor, y la razón de ser del diseño: nada de `exec` en el contenedor."""
    _, llamadas = _comprobar(entorno, resultado="ok")
    lanzadas = [linea for linea in llamadas if linea.startswith("run ")]
    assert len(lanzadas) == 1
    assert "--network red_default" in lanzadas[0]
    assert "psql" in lanzadas[0]
    assert "-h postgres" in lanzadas[0]
    assert not any(" exec " in f" {linea} " for linea in llamadas)


def test_la_contrasena_no_viaja_en_ningun_argumento(entorno) -> None:
    ejecucion, llamadas = _comprobar(entorno, resultado="clave_mala")
    assert CLAVE not in "\n".join(llamadas)
    assert CLAVE not in ejecucion.stdout + ejecucion.stderr


def test_con_otra_contrasena_falla_y_explica_las_dos_salidas(entorno) -> None:
    ejecucion, _ = _comprobar(entorno, resultado="clave_mala")
    assert ejecucion.returncode != 0
    mensaje = ejecucion.stderr + ejecucion.stdout
    assert "volumen_postgres_data" in mensaje
    # Salida 1: poner en el .env la contraseña con la que se creó el volumen.
    assert "POSTGRES_PASSWORD" in mensaje
    # Salida 2: recrear el volumen, con la orden escrita.
    assert "docker volume rm volumen_postgres_data" in mensaje


def test_nunca_borra_el_volumen_por_su_cuenta(entorno) -> None:
    _, llamadas = _comprobar(entorno, resultado="clave_mala")
    destructivas = [
        linea
        for linea in llamadas
        if linea.startswith(("volume", "rm", "kill", "stop"))
        or " down" in linea
        or (" rm " in f" {linea} " and not linea.startswith("run "))
    ]
    assert destructivas == []


def test_sin_contenedor_de_postgres_no_hay_nada_que_comprobar(entorno) -> None:
    ejecucion, llamadas = _comprobar(
        entorno, resultado="clave_mala", sin_contenedor=True
    )
    assert ejecucion.returncode == 0
    assert not any(linea.startswith("run ") for linea in llamadas)


def test_un_fallo_que_no_es_de_contrasena_no_se_presenta_como_tal(entorno) -> None:
    ejecucion, _ = _comprobar(entorno, resultado="otro_fallo")
    assert ejecucion.returncode != 0
    assert "docker volume rm" not in ejecucion.stderr + ejecucion.stdout


def test_si_el_arranque_del_stack_falla_setup_explica_la_contrasena(entorno) -> None:
    """`up -d` falla porque `migrate` no autentica: sin esto, el usuario sólo ve el servicio caído."""
    variables = {
        **os.environ,
        "REGISTRO": str(entorno["registro"]),
        "RESULTADO": "clave_mala",
        "SIN_CONTENEDOR": "",
        "FALLA_UP": "1",
        "SUPERADMIN_EMAIL": "a@example.org",
        "SUPERADMIN_PASSWORD": "x",
    }
    ejecucion = subprocess.run(
        [
            bash_del_proyecto(),
            "-c",
            'p=$(cygpath -u "$1" 2>/dev/null || printf %s "$1"); shift; PATH="$p:$PATH" exec "$BASH" "$@"',
            "_",
            str(entorno["bin"]),
            (RAIZ / "scripts" / "setup.sh").as_posix(),
            "--skip-checks",
            "--non-interactive",
        ],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        timeout=60,
        env=variables,
        check=False,
    )
    assert ejecucion.returncode != 0
    assert (
        "docker volume rm volumen_postgres_data" in ejecucion.stderr + ejecucion.stdout
    )
