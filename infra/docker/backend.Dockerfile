# Build from the repository root:
#   docker build -f infra/docker/backend.Dockerfile -t securebox-api .
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN groupadd --system securebox && useradd --system --gid securebox --create-home securebox

COPY apps/backend/pyproject.toml apps/backend/README.md ./
COPY apps/backend/app ./app
RUN pip install --no-cache-dir .

COPY apps/backend/alembic.ini ./
COPY apps/backend/migrations ./migrations

RUN mkdir -p /data && chown -R securebox:securebox /data /app

USER securebox

ENV SECUREBOX_DATABASE_URL=sqlite+pysqlite:////data/securebox.db \
    SECUREBOX_PROJECTS_ROOT=/data/projects \
    SECUREBOX_WORKSPACE_ROOT=/data/workspaces \
    SECUREBOX_CORS_ORIGINS=http://localhost:3000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --start-interval=1s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
