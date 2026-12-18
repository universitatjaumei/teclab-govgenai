"""#434 — las issues arregladas en `desarrollo` se etiquetan solas hasta que llegan a `main`.

Una issue con `Closes #N` sigue abierta hasta que el código llega a `main`. El workflow
`etiquetas.yml` la marca con `en desarrollo` al mezclarse la PR, para distinguir lo pendiente de
hacer de lo ya arreglado. Lo que se vigila es lo que lo haría peligroso o inútil: que etiquete
con `Parte de` (issue sin terminar), que escriba más de lo necesario o que interpole texto de la
PR en el guion.
"""

from __future__ import annotations

from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[3]
RUTA = RAIZ / ".github" / "workflows" / "etiquetas.yml"


def _datos() -> dict:
    return yaml.safe_load(RUTA.read_text(encoding="utf-8"))


def _disparador() -> dict:
    datos = _datos()
    # PyYAML lee la clave `on` como el booleano True.
    return datos.get("on", datos.get(True))


def _guion() -> str:
    pasos = [p for job in _datos()["jobs"].values() for p in job["steps"]]
    return "\n".join(p["run"] for p in pasos if "run" in p)


def test_should_run_only_when_a_pr_is_merged_into_desarrollo() -> None:
    pr = _disparador()["pull_request"]
    assert pr["types"] == ["closed"]
    assert pr["branches"] == ["desarrollo"]
    job = next(iter(_datos()["jobs"].values()))
    assert "merged == true" in job["if"]


def test_should_declare_read_only_root_and_write_issues_only_in_the_job() -> None:
    datos = _datos()
    assert datos["permissions"] == {"contents": "read"}
    job = next(iter(datos["jobs"].values()))
    assert job["permissions"]["issues"] == "write"
    assert job["permissions"].get("contents", "read") == "read"


def test_should_label_closing_keywords_and_not_parte_de() -> None:
    guion = _guion().lower()
    assert "en desarrollo" in guion
    assert "clos" in guion
    assert "resolv" in guion
    assert "parte de" not in guion, (
        "una issue parcial no está arreglada: no se etiqueta"
    )


def test_should_not_interpolate_pr_text_into_the_script() -> None:
    texto = RUTA.read_text(encoding="utf-8")
    assert "${{ github.event.pull_request.body }}" not in _guion()
    assert "${{ github.event.pull_request.title }}" not in _guion()
    assert "env:" in texto, "el cuerpo de la PR debe llegar por variable de entorno"
