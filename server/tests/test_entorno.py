"""`bash_del_proyecto()` — el bash con el que los tests ejecutan los guiones de `scripts/` (#423).

En Windows, `subprocess.run(["bash", …])` y `shutil.which("bash")` encuentran antes
`C:\\Windows\\System32\\bash.exe`, el lanzador de WSL, aunque se lance desde Git Bash. Ese bash no ve
las rutas `C:/…`. La resolución es explícita y no tiene reserva silenciosa.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from server.tests import entorno


@pytest.fixture(autouse=True)
def _sin_cache(monkeypatch):
    monkeypatch.delenv("GOVGENAI_BASH", raising=False)
    entorno.bash_del_proyecto.cache_clear()
    yield
    entorno.bash_del_proyecto.cache_clear()


def _git_falso(tmp_path: Path, *, con_bash: bool) -> Path:
    raiz = tmp_path / "Git"
    (raiz / "ucrt64" / "libexec" / "git-core").mkdir(parents=True)
    (raiz / "bin").mkdir()
    if con_bash:
        (raiz / "bin" / "bash.exe").write_text("")
    return raiz


def _como_windows(monkeypatch, raiz: Path) -> None:
    monkeypatch.setattr(entorno.sys, "platform", "win32")
    monkeypatch.setattr(
        entorno.subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(
            a, 0, stdout=f"{(raiz / 'ucrt64' / 'libexec' / 'git-core').as_posix()}\n", stderr=""
        ),
    )

    def _nunca(*_a, **_k):
        raise AssertionError("en Windows no se consulta el PATH: ahí está System32")

    monkeypatch.setattr(entorno.shutil, "which", _nunca)


def test_la_variable_de_escape_gana(monkeypatch, tmp_path):
    bash = tmp_path / "mi-bash"
    bash.write_text("")
    monkeypatch.setenv("GOVGENAI_BASH", str(bash))
    assert entorno.bash_del_proyecto() == str(bash)


def test_la_variable_de_escape_que_no_existe_es_un_error_y_no_se_ignora(monkeypatch, tmp_path):
    monkeypatch.setenv("GOVGENAI_BASH", str(tmp_path / "no-existe"))
    with pytest.raises(RuntimeError, match="GOVGENAI_BASH"):
        entorno.bash_del_proyecto()


def test_en_windows_es_el_bash_de_git_y_nunca_el_del_path(monkeypatch, tmp_path):
    raiz = _git_falso(tmp_path, con_bash=True)
    _como_windows(monkeypatch, raiz)
    assert Path(entorno.bash_del_proyecto()) == raiz / "bin" / "bash.exe"


def test_en_windows_sin_bash_de_git_dice_que_hacer(monkeypatch, tmp_path):
    _como_windows(monkeypatch, _git_falso(tmp_path, con_bash=False))
    with pytest.raises(RuntimeError, match=r"Git for Windows.*GOVGENAI_BASH"):
        entorno.bash_del_proyecto()


def test_en_linux_es_el_bash_del_path(monkeypatch):
    monkeypatch.setattr(entorno.sys, "platform", "linux")
    monkeypatch.setattr(entorno.shutil, "which", lambda nombre: f"/usr/bin/{nombre}")
    assert entorno.bash_del_proyecto() == "/usr/bin/bash"


def test_en_linux_sin_bash_es_un_error(monkeypatch):
    monkeypatch.setattr(entorno.sys, "platform", "linux")
    monkeypatch.setattr(entorno.shutil, "which", lambda _nombre: None)
    with pytest.raises(RuntimeError, match="GOVGENAI_BASH"):
        entorno.bash_del_proyecto()
