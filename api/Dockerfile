# syntax=docker/dockerfile:1
#
# The API image. Uses the official uv base (Python 3.12 + uv), installs
# dependencies in their own cached layer, bakes the embedding model into the
# image, and on start applies migrations then serves uvicorn.

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 \
    HOME=/app \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Dependencies first — this layer is cached and only rebuilds when the lockfile
# changes, so code edits don't reinstall the world.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Then the application source, and install the project itself.
COPY . .
RUN uv sync --frozen --no-dev

# Bake the ~130 MB embedding model into the image so the first request in
# production doesn't stall downloading it. HOME is fixed, so the cache fastembed
# writes here is the same one the running app reads.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5')"

EXPOSE 8000

# Apply migrations, then serve. Railway injects $PORT; default to 8000 locally.
CMD ["sh", "-c", "alembic upgrade head && uvicorn radar.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
