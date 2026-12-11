FROM node:24-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.13.14 AS uv
FROM python:3.13-slim-bookworm AS runtime
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    DAILY_BREW_MODE=production \
    PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-python-downloads \
    && groupadd --system --gid 10001 brew \
    && useradd --system --uid 10001 --gid brew --no-create-home brew \
    && install -d -o brew -g brew /app/data
COPY src/ ./src/
COPY kb/ ./kb/
COPY scripts/import_support_data.py ./scripts/
COPY scripts/backup_support_db.py scripts/verify_support_db_backup.py ./scripts/
COPY --from=frontend /build/dist ./frontend/dist
USER 10001:10001
EXPOSE 8000
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"]
CMD ["uvicorn","daily_brew.api.main:app","--app-dir","src","--host","0.0.0.0","--port","8000","--workers","1","--no-proxy-headers","--no-access-log"]
