# syntax=docker/dockerfile:1
ARG PYTHON_BASE=python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

FROM node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.13.14@sha256:c27ad011934a5ce853963fef628d402706dac38f6621bf9ccdae416e8fb225e8 AS uv
FROM ${PYTHON_BASE} AS runtime
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    DAILY_BREW_MODE=production \
    PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN --mount=type=bind,from=uv,source=/uv,target=/usr/local/bin/uv \
    set -eux; \
    set --; \
    for package in libc6 libc-bin libsqlite3-0 openssl libssl3 libssl3t64 \
        util-linux util-linux-extra mount libblkid1 libmount1 libsmartcols1 libuuid1 \
        libpam0g libpam-modules libpam-modules-bin libpam-runtime zlib1g perl-base \
        passwd login libzstd1; do \
        if [ "$(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null || true)" = installed ]; then \
            set -- "$@" "$package"; \
        fi; \
    done; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --only-upgrade --no-install-recommends "$@"; \
    rm -rf /var/lib/apt/lists/*; \
    /usr/local/bin/python -m pip uninstall --yes pip; \
    rm -rf /usr/local/lib/python3.13/ensurepip/_bundled; \
    uv sync --locked --no-dev --no-python-downloads \
    && groupadd --system --gid 10001 brew \
    && useradd --system --uid 10001 --gid brew --no-create-home brew \
    && install -d -o brew -g brew /app/data
COPY src/ ./src/
COPY kb/ ./kb/
COPY data/orders.csv data/tickets.csv ./demo/
COPY scripts/import_support_data.py ./scripts/
COPY scripts/backup_support_db.py scripts/verify_support_db_backup.py ./scripts/
COPY --from=frontend /build/dist ./frontend/dist
COPY THIRD_PARTY_NOTICES ./
USER 10001:10001
EXPOSE 8000
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s CMD ["python","-c","import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT', '8000') + '/health', timeout=2).close()"]
CMD ["sh","-c","exec uvicorn daily_brew.api.main:app --app-dir src --host 0.0.0.0 --port \"${PORT:-8000}\" --workers 1 --no-proxy-headers --no-access-log --timeout-graceful-shutdown 20"]
