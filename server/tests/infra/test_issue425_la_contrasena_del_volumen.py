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

import json
import os
import shlex
import shutil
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
      *" config "*)
        # `CONFIG_REAL` delega en el Compose de verdad; si no, imita su JSON (una clave por línea).
        [ -z "$CONFIG_REAL" ] || exec "$CONFIG_REAL" "$@"
        [ -z "$CONFIG_FALLA" ] || { printf 'compose: fichero no válido\n' >&2; exit 1; }
        printf '{\n  "services": {\n    "postgres": {\n      "environment": {\n'
        printf '        "POSTGRES_DB": "%s",\n        "POSTGRES_PASSWORD": "%s",\n' "${RESUELTA_DB:-govgenai}" "${RESUELTA_PASSWORD}"
        printf '        "POSTGRES_USER": "%s"\n      }\n    }\n  }\n}\n' "${RESUELTA_USER:-govgenai}"
        exit 0 ;;
      *" ps -q "*)
        [ -z "$PS_FALLA" ] || { printf 'Cannot connect to the Docker daemon\n' >&2; exit 1; }
        [ -n "$SIN_CONTENEDOR" ] || printf 'cid123\n' ;;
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
    # Sólo para los tests: lo que habría recibido `psql` en su entorno.
    printf '%s' "$PGPASSWORD" > "$REGISTRO.pgpassword"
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
    entorno: dict[str, Path],
    *,
    resultado: str,
    sin_contenedor: bool = False,
    extra: dict[str, str] | None = None,
    compose_file: Path | None = None,
):
    # Compose da precedencia a las variables del proceso sobre el `--env-file`: se quitan las del
    # entorno de la sesión para que lo único que cuente sea el fichero del test.
    heredado = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("POSTGRES_", "PGPASSWORD"))
    }
    variables = {
        **heredado,
        "REGISTRO": str(entorno["registro"]),
        "RESULTADO": resultado,
        "SIN_CONTENEDOR": "1" if sin_contenedor else "",
        # Lo que el falso `compose config` dice haber resuelto: por omisión, la del fichero.
        "RESUELTA_PASSWORD": CLAVE,
        **(extra or {}),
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
            *(["--compose-file", str(compose_file)] if compose_file else []),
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


def _clave_recibida_por_psql(entorno: dict[str, Path]) -> str:
    # En bytes: `read_text` traduciría un `\r` de la contraseña en `\n`.
    return Path(f"{entorno['registro']}.pgpassword").read_bytes().decode("utf-8")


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


def test_el_mensaje_no_afirma_mas_de_lo_que_sabe(entorno) -> None:
    """Postgres sólo dice que rechaza la contraseña: no que el .env esté mal ni que haya que borrar."""
    ejecucion, _ = _comprobar(entorno, resultado="clave_mala")
    mensaje = ejecucion.stderr
    assert "no es la contraseña con la que se creó" not in mensaje
    assert "Compose" in mensaje
    assert "antes de recrear" in mensaje.lower()
    # La opción que conserva los datos va antes que la que los destruye.
    assert mensaje.index("Conservar los datos") < mensaje.index("docker volume rm")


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


def test_la_contrasena_y_el_usuario_son_los_que_compose_resuelve(entorno) -> None:
    """Compose, no una lectura propia del `.env`, decide qué valores llegan a Postgres (#425)."""
    entorno["env"].write_text(
        "POSTGRES_USER=lo_que_dice_el_fichero\nPOSTGRES_PASSWORD=en-bruto # nota\n",
        encoding="utf-8",
    )
    _, llamadas = _comprobar(
        entorno,
        resultado="ok",
        extra={
            "RESUELTA_PASSWORD": "resuelta-por-compose",
            "RESUELTA_USER": "usuario_c",
        },
    )
    assert _clave_recibida_por_psql(entorno) == "resuelta-por-compose"
    lanzada = next(linea for linea in llamadas if linea.startswith("run "))
    assert "-U usuario_c" in lanzada
    assert "lo_que_dice_el_fichero" not in lanzada


def test_compose_recibe_el_env_file_indicado(entorno) -> None:
    _, llamadas = _comprobar(entorno, resultado="ok")
    configs = [linea for linea in llamadas if " config " in f" {linea} "]
    assert len(configs) == 1
    assert f"--env-file {entorno['env']}" in configs[0]


def test_la_salida_de_config_no_se_vuelca_en_ninguna_parte(entorno) -> None:
    """`config` imprime todas las contraseñas del proyecto: se captura y no se reenvía."""
    ejecucion, _ = _comprobar(
        entorno, resultado="ok", extra={"RESUELTA_PASSWORD": "solo-para-psql-777"}
    )
    assert "solo-para-psql-777" not in ejecucion.stdout + ejecucion.stderr


def test_si_compose_no_puede_resolver_la_configuracion_lo_dice_y_falla(entorno) -> None:
    ejecucion, llamadas = _comprobar(
        entorno, resultado="ok", extra={"CONFIG_FALLA": "1"}
    )
    assert ejecucion.returncode != 0
    assert "no ha podido resolver" in ejecucion.stderr
    assert not any(linea.startswith("run ") for linea in llamadas)


def test_si_compose_ps_falla_no_se_dice_que_el_contenedor_no_esta_en_marcha(
    entorno,
) -> None:
    """Un `ps` roto (Docker parado, YAML no válido) no es lo mismo que «no hay contenedor»."""
    ejecucion, llamadas = _comprobar(entorno, resultado="ok", extra={"PS_FALLA": "1"})
    assert ejecucion.returncode != 0
    mensaje = ejecucion.stderr + ejecucion.stdout
    assert "no está en marcha" not in mensaje
    assert "docker compose" in ejecucion.stderr
    assert not any(linea.startswith("run ") for linea in llamadas)


def test_ps_sin_contenedor_sigue_siendo_sin_comprobar_y_sale_bien(entorno) -> None:
    ejecucion, _ = _comprobar(entorno, resultado="ok", sin_contenedor=True)
    assert ejecucion.returncode == 0
    assert "sin comprobar" in ejecucion.stdout


@pytest.mark.parametrize(
    "escapada",
    [
        r"a\u2028b",
        r"a\u2029b",
        r"a\rb\bc\fd\te\/f",
        r"\ud83d\ude00x",
        r"x\u003cy\u0026z\u003e",
        r"caf\u00e9",
        r"dos\\barras\"comilla",
    ],
)
def test_los_escapes_de_json_se_decodifican_enteros(entorno, escapada: str) -> None:
    """Una contraseña válida no puede cambiar al decodificarla: sería un falso desajuste (#425)."""
    esperada = json.loads(f'"{escapada}"')
    _comprobar(entorno, resultado="ok", extra={"RESUELTA_PASSWORD": escapada})
    assert _clave_recibida_por_psql(entorno) == esperada


def test_las_ordenes_propuestas_conservan_la_ruta_y_el_env_file(
    entorno, tmp_path: Path
) -> None:
    """Con otro fichero Compose u otro .env, un `-f stack.yml` a secas actuaría sobre otro stack."""
    carpeta = tmp_path / "con espacios"
    carpeta.mkdir()
    compose = carpeta / "stack.yml"
    compose.write_text("services: {}\n", encoding="utf-8")
    ejecucion, _ = _comprobar(entorno, resultado="clave_mala", compose_file=compose)
    ordenes = [
        shlex.split(linea.removeprefix("ERROR:").strip())
        for linea in ejecucion.stderr.splitlines()
        if "docker compose" in linea
    ]
    esperado = [
        "docker",
        "compose",
        "-f",
        str(compose),
        "--env-file",
        str(entorno["env"]),
    ]
    abajo = next(o[-1] for o in ordenes if o[-1] in ("down",))
    assert abajo == "down"
    for orden in ordenes:
        assert orden[:6] == esperado, orden
    assert any(o[-3:] == ["up", "-d", "postgres"] for o in ordenes)


def test_el_diagnostico_de_compose_tambien_conserva_los_argumentos(
    entorno, tmp_path: Path
) -> None:
    compose = tmp_path / "otro" / "stack.yml"
    compose.parent.mkdir()
    compose.write_text("services: {}\n", encoding="utf-8")
    ejecucion, _ = _comprobar(
        entorno, resultado="ok", compose_file=compose, extra={"PS_FALLA": "1"}
    )
    orden = next(
        shlex.split(linea.strip().removeprefix("ERROR:").strip().split(": ", 1)[-1])
        for linea in ejecucion.stderr.splitlines()
        if "Para ver el motivo" in linea
    )
    assert orden[:6] == [
        "docker",
        "compose",
        "-f",
        str(compose),
        "--env-file",
        str(entorno["env"]),
    ]


_COMPOSE_MINIMO = """services:
  postgres:
    image: pgvector/pgvector:0.8.7-pg16
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-govgenai}
      POSTGRES_USER: ${POSTGRES_USER:-govgenai}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-govgenai_dev}
"""

_COMPOSE_REAL = shutil.which("docker")


def _compose_real_disponible() -> bool:
    if _COMPOSE_REAL is None:
        return False
    try:
        return (
            subprocess.run(
                [_COMPOSE_REAL, "compose", "version"],
                capture_output=True,
                timeout=30,
                check=False,
            ).returncode
            == 0
        )
    except (OSError, subprocess.TimeoutExpired):
        return False


@pytest.mark.skipif(
    not _compose_real_disponible(), reason="docker compose no está disponible"
)
@pytest.mark.parametrize(
    ("linea_del_env", "esperada"),
    [
        ("POSTGRES_PASSWORD=clave1 # comentario al final", "clave1"),
        ("export POSTGRES_PASSWORD = clave2", "clave2"),
        ("POSTGRES_PASSWORD='con$dolar'", "con$dolar"),
        ('POSTGRES_PASSWORD="con\\"comilla"', 'con"comilla'),
        ("POSTGRES_PASSWORD=dos$$dolares", "dos$dolares"),
        ("POSTGRES_PASSWORD='a<b&c>d'", "a<b&c>d"),
        ("POSTGRES_PASSWORD='a\\b'", "a\\b"),
    ],
)
def test_con_el_compose_de_verdad_se_lee_lo_mismo_que_lee_compose(
    entorno, tmp_path: Path, linea_del_env: str, esperada: str
) -> None:
    """Los formatos del `.env` que una lectura con `grep` y `cut` entendía mal (#425)."""
    compose = tmp_path / "docker-compose.yml"
    compose.write_text(_COMPOSE_MINIMO, encoding="utf-8")
    entorno["env"].write_text(f"{linea_del_env}\n", encoding="utf-8")
    ejecucion, _ = _comprobar(
        entorno,
        resultado="ok",
        compose_file=compose,
        extra={"CONFIG_REAL": Path(_COMPOSE_REAL).as_posix()},
    )
    assert ejecucion.returncode == 0, ejecucion.stderr
    assert _clave_recibida_por_psql(entorno) == esperada
