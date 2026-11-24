# radar (api)

The Python backend for **AI Research Radar**: ingestion, extraction, indexing,
retrieval, grounded chat, tracing and evals.

See the [repo README](../README.md) for the full picture. Quick start:

```bash
uv sync                       # create the venv and install deps
uv run uvicorn radar.main:app --reload   # serve the API at http://localhost:8000
uv run pytest                 # run the tests
```

`GET /health` returns `{"status": "ok"}`.
