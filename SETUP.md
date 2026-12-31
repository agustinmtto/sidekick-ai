# Ejecutar Sidekick AI localmente

Requiere Python 3.12 y [uv](https://docs.astral.sh/uv/).

```powershell
uv sync --locked --python 3.12
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Configurá `OPENAI_API_KEY` en el archivo .env. Opcionalmente, configurá `SERPER_API_KEY` para habilitar las búsquedas. Para navegar con el navegador visible, instalá Chromium y configurá `ENABLE_BROWSER=true` y `BROWSER_VISIBLE=true`.

```powershell
uv run playwright install chromium
uv run --locked python app.py
```

Abrí http://127.0.0.1:7860. La instalación de Chromium es opcional si la navegación está deshabilitada. Consultá [.env.example](.env.example) para las demás variables.

Para ejecutar las pruebas automatizadas:

```powershell
uv run --locked python -m unittest discover -s tests -v
```

Este proyecto de aprendizaje se ejecuta localmente. Los checkpoints están en memoria y los directorios de sesión limitan las rutas de archivos, sin ofrecer aislamiento a nivel del sistema operativo. Los controles de red del navegador y la evaluación tienen limitaciones. Evitá exponer la demo como servicio público.
