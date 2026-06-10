# GraphQL API image. Uses uv for fast, reproducible installs.
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.5.11 /uv /usr/local/bin/uv

WORKDIR /app

# Install only the API dependency group for a lean image.
COPY pyproject.toml /app/pyproject.toml
RUN uv pip install --system --no-cache ".[api]"

COPY graphql-api/app /app/app
COPY feast/feature_repo /app/feast/feature_repo

ENV FEAST_REPO_PATH=/app/feast/feature_repo

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
