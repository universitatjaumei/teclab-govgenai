"""Prueba temporal de #429: un `["bash"` a secas tiene que poner en rojo `entorno-windows`."""

import subprocess


def test_demo() -> None:
    subprocess.run(["bash", "-c", "true"], check=True)
