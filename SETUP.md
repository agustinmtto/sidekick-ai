# Run Sidekick AI locally

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```powershell
uv sync --locked --python 3.12
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set `OPENAI_API_KEY` in your local .env. Optionally set `SERPER_API_KEY` to enable search. For visible browsing, install Chromium and configure `ENABLE_BROWSER=true` and `BROWSER_VISIBLE=true`.

```powershell
uv run playwright install chromium
uv run --locked python app.py
```

Open http://127.0.0.1:7860. The browser install is optional when browsing is disabled. See [.env.example](.env.example) for other settings.

Run the automated regression suite with:

```powershell
uv run --locked python -m unittest discover -s tests -v
```

This learning project runs locally. Checkpoints are in memory; file directories constrain tool paths but do not provide operating-system isolation. Browser network checks are best-effort and the evaluator is probabilistic. Do not expose the demo as a public service.
