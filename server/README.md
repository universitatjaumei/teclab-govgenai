# `automatia-server` — el servidor de Gov Gen AI Platform

API FastAPI de la plataforma: asistentes RAG y agénticos, ingesta del corpus, redacción de
informes, curación de portales y la superficie administrativa.

La documentación vive en [`../docs/`](../docs/); el mapa de módulos y las reglas de contribución,
en [`../AGENTS.md`](../AGENTS.md).

## Arrancar en local

El arranque está escrito una sola vez, en [`../docs/INSTALACION.md`](../docs/INSTALACION.md) §3.
Dos datos que conviene tener presentes al trabajar desde este directorio: el esquema lo define
Alembic, y sólo Alembic, y el servidor se arranca **desde la raíz del repositorio**, no desde aquí,
porque el paquete importable es `server.app` y la raíz tiene que estar en `sys.path`.

## Tests

```bash
uv run pytest tests              # desde Git Bash, no desde PowerShell
```

`tests/infra/test_setup_script.py` invoca `bash`, que en PowerShell resuelve al lanzador de WSL y
da falsos rojos. CI corre con `-n0` a propósito: el paralelismo esconde el estado filtrado entre
tests.
