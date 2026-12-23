"""#409 — `docs/INSTALACION.md` es la única fuente de la instalación y su Camino B funciona.

El Camino B, en el orden en que estaba escrito, fallaba en un clon nuevo: `generate:api` iba antes
de exportar el contrato, un `cd` dejaba el siguiente en el directorio equivocado y la comprobación
decía `ok` donde la aplicación dice `healthy`. Cada caso de aquí cierra una de esas formas de
volver a fallar.
"""
from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
INSTALACION = RAIZ / "docs" / "INSTALACION.md"
MAIN = RAIZ / "server" / "app" / "main.py"


def _texto(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


def _seccion(texto: str, encabezado: str) -> str:
    """El cuerpo de la sección `## encabezado…`, hasta la siguiente `## `."""
    coincidencia = re.search(
        rf"^## {re.escape(encabezado)}.*?$(.*?)(?=^## |\Z)", texto, re.DOTALL | re.MULTILINE
    )
    assert coincidencia, f"no encuentro la sección «{encabezado}» en {INSTALACION.name}"
    return coincidencia.group(1)


def _ordenes_del_camino_b() -> list[str]:
    """Las líneas de órdenes del primer bloque de código del Camino B, sin comentarios."""
    cuerpo = _seccion(_texto(INSTALACION), "3. Camino B")
    bloque = re.search(r"```bash\n(.*?)```", cuerpo, re.DOTALL)
    assert bloque, "el Camino B no tiene un bloque de órdenes"
    return [
        linea.split("#", 1)[0].strip()
        for linea in bloque.group(1).splitlines()
        if linea.split("#", 1)[0].strip()
    ]


def test_el_camino_b_es_un_unico_bloque_que_parte_del_clon() -> None:
    ordenes = _ordenes_del_camino_b()
    assert ordenes[0].startswith("git clone "), ordenes[0]
    assert ordenes[1] == "git switch desarrollo", ordenes[1]
    cuerpo = _seccion(_texto(INSTALACION), "3. Camino B")
    assert cuerpo.count("```bash") == 1, "el Camino B vuelve a estar partido en varios bloques"


def test_el_contrato_se_exporta_antes_de_generar_el_cliente() -> None:
    """Sin `openapi.json`, `generate:api` falla con ENOENT y `npm run dev` con un error de Vite."""
    ordenes = _ordenes_del_camino_b()
    exportar = next(i for i, o in enumerate(ordenes) if "export_openapi.py" in o)
    generar = next(i for i, o in enumerate(ordenes) if "generate:api" in o)
    assert exportar < generar, "`generate:api` va antes de exportar el contrato"


def test_ningun_cd_del_camino_b_arrastra_al_siguiente_comando() -> None:
    """`cd server; …` seguido de `cd frontend` falla: ya se está en `server/`."""
    sueltos = [o for o in _ordenes_del_camino_b() if re.match(r"cd\s", o)]
    assert sueltos == [], f"`cd` fuera de un subshell: {sueltos}; usar `(cd dir && orden)`"


def test_antes_de_migrar_se_comprueba_la_contrasena_del_volumen() -> None:
    ordenes = _ordenes_del_camino_b()
    comprobar = next(i for i, o in enumerate(ordenes) if "comprobar_entorno.sh contrasena" in o)
    migrar = next(i for i, o in enumerate(ordenes) if "alembic upgrade" in o)
    assert comprobar < migrar


def test_health_dice_lo_que_devuelve_la_aplicacion() -> None:
    en_el_codigo = re.search(
        r"async def health\(\).*?return \{\"status\": \"(\w+)\"\}", _texto(MAIN), re.DOTALL
    )
    assert en_el_codigo, "no encuentro `health()` en main.py"
    documentados = re.findall(r'\{"status":\s*"(\w+)"\}', _texto(INSTALACION))
    assert documentados, "INSTALACION.md no dice qué devuelve /health"
    assert set(documentados) == {en_el_codigo.group(1)}, documentados


def test_la_raiz_sin_ruta_se_explica() -> None:
    """`GET /` da 404 y quien acaba de arrancar el backend no sabe si funciona."""
    texto = _texto(INSTALACION)
    assert "devuelve 404" in texto, "INSTALACION.md no dice que `/` devuelve 404"
    assert "ninguna ruta en `/`" in texto, "INSTALACION.md no explica que `/` no tiene ruta"


def test_ningun_documento_usa_en_absoluto_como_calco_de_imports_absolutos() -> None:
    assert "en absoluto" not in _texto(INSTALACION)


def _requisitos() -> str:
    return _seccion(_texto(INSTALACION), "1. Qué hace falta")


def test_los_requisitos_distinguen_windows_y_wsl() -> None:
    requisitos = _requisitos()
    for palabra in ("Windows", "WSL", "Git Bash"):
        assert palabra in requisitos, palabra


def test_la_version_de_node_es_la_que_declara_el_repositorio() -> None:
    """El documento pedía «Node 20 o superior» cuando `jsdom` exige 22.22 o 24.15."""
    declarada = _texto(RAIZ / ".nvmrc").strip()
    requisitos = _requisitos()
    assert f"Node {declarada}" in requisitos, f"los requisitos no piden Node {declarada}"
    assert "Node 20" not in requisitos


def test_el_clon_de_wsl_va_en_el_sistema_de_ficheros_de_wsl() -> None:
    requisitos = _requisitos()
    assert "/mnt/" in requisitos
    assert "~/" in requisitos


def test_los_puertos_80_y_443_se_dicen_entre_los_requisitos_de_ejecutar_la_app() -> None:
    requisitos = _requisitos()
    for dato in ("80", "443", "netstat", "ss -ltn"):
        assert dato in requisitos, f"falta «{dato}» en los requisitos"


#: Órdenes del arranque de desarrollo. Escritas en dos sitios, una se queda atrás sin que nadie
#: lo note: es lo que pasó con `/health`, el orden de `generate:api` y el `cd` de `export_openapi`.
_ORDENES_DEL_ARRANQUE = (
    "uvicorn",
    "alembic upgrade",
    "docker compose up",
    "generate:api",
    "export_openapi",
    "npm install",
    "npm ci",
    "uv sync",
)

_DOCUMENTOS_QUE_SOLO_ENLAZAN = (RAIZ / "README.md", RAIZ / "server" / "README.md")


def test_readme_y_server_readme_no_repiten_el_arranque() -> None:
    repetidas = [
        f"{ruta.relative_to(RAIZ).as_posix()}: {orden}"
        for ruta in _DOCUMENTOS_QUE_SOLO_ENLAZAN
        for orden in _ORDENES_DEL_ARRANQUE
        if orden in _texto(ruta)
    ]
    assert repetidas == [], (
        f"el arranque está escrito fuera de INSTALACION.md: {repetidas}. "
        "Esos documentos sólo enlazan: `docs/INSTALACION.md` es la única fuente."
    )


def test_readme_y_server_readme_enlazan_a_instalacion() -> None:
    for ruta in _DOCUMENTOS_QUE_SOLO_ENLAZAN:
        assert "docs/INSTALACION.md" in _texto(ruta), ruta.relative_to(RAIZ).as_posix()


def test_el_readme_no_usa_en_absoluto_como_calco() -> None:
    assert "en absoluto" not in _texto(RAIZ / "README.md")


#: Documentos que presentaban «la suite, desde Git Bash» como remedio. Es falso desde #423: en
#: un Windows con WSL, el `bash` de `System32` es el lanzador de WSL, pero los tests que ejecutan
#: un guion localizan por su cuenta el de Git (`server/tests/entorno.py`).
_DOCUMENTOS_DEL_REMEDIO = (
    "AGENTS.md",
    "README.md",
    "server/README.md",
    "docs/INSTALACION.md",
    "docs/ESPECIFICACIONES.md",
)
_REMEDIO_FALSO = re.compile(
    r"desde Git Bash,? no|se ejecuta\s+\*\*desde Git Bash|resuelve(?:n)? al lanzador de WSL"
    r"|da (?:diez )?rojos de entorno",
    re.IGNORECASE,
)


def test_ningun_documento_presenta_git_bash_como_remedio_de_la_suite() -> None:
    culpables = [
        f"{ruta}: «{encontrado.group(0)}»"
        for ruta in _DOCUMENTOS_DEL_REMEDIO
        if (encontrado := _REMEDIO_FALSO.search(_texto(RAIZ / ruta)))
    ]
    assert culpables == [], culpables


def test_la_documentacion_dice_que_la_suite_necesita_el_env_y_docker() -> None:
    """Lo que de verdad hace falta antes de `pytest`, y que ningún documento decía."""
    texto = _texto(INSTALACION)
    assert "Antes de `pytest` hacen falta el `.env` y Docker encendido" in texto


def test_el_almacen_s3_se_llama_seaweedfs_y_no_minio() -> None:
    """La tabla de variables llamaba «s3/MinIO» a un almacén que ya es SeaweedFS (#312)."""
    assert "`s3`/MinIO" not in _texto(INSTALACION)
    assert "`s3` (SeaweedFS)" in _texto(INSTALACION)


def test_el_aviso_de_powershell_distingue_la_version() -> None:
    """`&&` falta sólo en Windows PowerShell 5.1; PowerShell 7 lo admite."""
    texto = _texto(INSTALACION)
    assert "`&&` no existe en PowerShell.**" not in texto
    assert "Windows PowerShell 5.1" in texto
    assert "PowerShell 7 sí lo admite" in texto


def test_contributing_ya_no_dice_que_la_shell_del_proyecto_es_powershell() -> None:
    """`AGENTS.md` fija bash como la shell del proyecto; #405 ya lo quitó de allí."""
    texto = _texto(RAIZ / "CONTRIBUTING.md")
    assert "Shell del proyecto: PowerShell" not in texto
    assert "Shell del proyecto: bash" in texto


def test_la_estructura_de_modulos_es_la_que_hay_en_el_disco() -> None:
    """CONTRIBUTING citaba `expedientes`, que no existe y se decidió no hacer, y omitía dos."""
    en_disco = {p.name for p in (RAIZ / "server" / "app" / "modules").iterdir() if p.is_dir()}
    en_disco.discard("__pycache__")
    linea = next(
        linea
        for linea in _texto(RAIZ / "CONTRIBUTING.md").splitlines()
        if linea.startswith("server/ ")
    )
    citados = set(re.search(r"modules/\{([^}]*)\}", linea).group(1).split(","))  # type: ignore[union-attr]
    assert citados == en_disco, f"CONTRIBUTING cita {sorted(citados)} y hay {sorted(en_disco)}"


def test_el_hook_de_registro_de_actividad_se_registra_con_uv_run() -> None:
    """`py -3` no existe en Linux ni en WSL; `uv` es un requisito del proyecto en los tres."""
    texto = _texto(RAIZ / "docs" / "REGISTRO_ACTIVIDAD_IA.md")
    orden = re.search(r'"command":\s*"([^"]*registrar_actividad_claude\.py)"', texto)
    assert orden, "no encuentro la orden del hook en REGISTRO_ACTIVIDAD_IA.md"
    assert orden.group(1).startswith("uv run "), orden.group(1)


def test_postgres_se_levanta_esperando_a_que_acepte_conexiones() -> None:
    """Sin `--wait`, la comprobación de la contraseña corre con un volumen nuevo antes de que
    Postgres acepte conexiones y da «Connection refused» (ronda 1 del Prompt 43, PR #442)."""
    levantar = [o for o in _ordenes_del_camino_b() if o.startswith("docker compose up")]
    assert levantar, "el Camino B no levanta Postgres"
    assert all("--wait" in o for o in levantar), levantar


def test_ningun_documento_encadena_cd_con_punto_y_coma() -> None:
    """`cd server; … cd frontend` deja el segundo `cd` en el directorio equivocado: es el defecto
    del Camino B original, y CONTRIBUTING.md conservaba otra copia (ronda 1, PR #442)."""
    for ruta in ("README.md", "CONTRIBUTING.md", "server/README.md", "docs/INSTALACION.md"):
        assert not re.search(r"cd (?:server|frontend);", _texto(RAIZ / ruta)), ruta


def test_el_npmrc_se_nombra_con_su_ruta() -> None:
    """El documento afirma que `frontend/.npmrc` activa `engine-strict`: que sea verdad."""
    npmrc = _texto(RAIZ / "frontend" / ".npmrc")
    assert re.search(r"^engine-strict\s*=\s*true\s*$", npmrc, re.MULTILINE)
    requisitos = _requisitos()
    assert "`frontend/.npmrc`" in requisitos


def _lineas_de_codigo(texto: str) -> list[str]:
    """Las líneas que están dentro de bloques ``` de un documento."""
    dentro, salida = False, []
    for linea in texto.splitlines():
        if linea.strip().startswith("```"):
            dentro = not dentro
        elif dentro:
            salida.append(linea.strip())
    return salida


def test_los_bloques_de_instalacion_no_dejan_un_cd_suelto_ni_un_uv_sync_sin_lock() -> None:
    """El bloque de §4.1 (`cd server` y `uv sync --extra …`) lo intercalaba quien seguía el
    Camino B: dejaba el directorio cambiado y relockeaba en silencio (ronda 2, PR #442)."""
    codigo = _lineas_de_codigo(_texto(INSTALACION))
    sueltos = [
        c
        for c in codigo
        if not c.startswith(("(", "git clone ")) and re.search(r"(?:^|&&|\|\||;)\s*cd\s", c)
    ]
    assert sueltos == [], f"`cd` suelto: {sueltos}"
    sin_lock = [c for c in codigo if re.search(r"\buv\s+sync\b", c) and "--locked" not in c]
    assert sin_lock == [], f"`uv sync` sin --locked: {sin_lock}"


def test_el_healthcheck_de_postgres_prueba_por_tcp() -> None:
    """`--wait` espera al healthcheck. Sin `-h`, `pg_isready` entra por el socket Unix y da
    «healthy» mientras el entrypoint ejecuta la inicialización de un volumen nuevo con un
    servidor temporal que sólo escucha en el socket: la comprobación de la contraseña, que entra
    por TCP, recibe «Connection refused» (ronda 2, PR #442)."""
    import yaml

    compose = yaml.safe_load(_texto(RAIZ / "docker-compose.yml"))
    prueba = " ".join(compose["services"]["postgres"]["healthcheck"]["test"])
    assert "pg_isready" in prueba
    assert "-h 127.0.0.1" in prueba, prueba
