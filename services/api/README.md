# Heloyu backend (`heloyu` package)

FastAPI application and Celery worker, sharing one codebase (modular monolith). Python 3.12, managed with uv.

```
src/heloyu/
  core/            settings (pydantic-settings) and logging
  infrastructure/  database engine/session, Redis client, Celery app
  modules/         business modules; only `health` exists so far
  integrations/    third-party clients (none yet)
  main.py          FastAPI app factory   → uvicorn heloyu.main:app
  worker.py        Celery entry point    → celery -A heloyu.worker worker|beat
migrations/        Alembic (async), no revisions yet
tests/
```

```bash
uv sync                      # install (creates .venv)
uv run pytest                # tests
uv run ruff check . && uv run ruff format --check .
uv run mypy                  # strict type check
```

In Docker it runs as the `api`, `worker` and `beat` services in the root `compose.yaml`. See [docs/architecture.md](../../docs/architecture.md).
