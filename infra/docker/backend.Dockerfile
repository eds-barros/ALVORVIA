# syntax=docker/dockerfile:1.7
# Imagem da API e dos workers (ADR-0008). Build a partir da raiz do repositório:
#   docker build -f infra/docker/backend.Dockerfile -t alvorvia-backend .

FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /usr/local/bin/uv
WORKDIR /app

# ---------------------------------------------------------------- dependências
FROM base AS deps
COPY backend/pyproject.toml backend/uv.lock ./
ARG UV_EXTRAS=""
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project $UV_EXTRAS

# ---------------------------------------------------------------- desenvolvimento e CI
FROM deps AS dev
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --extra dev
COPY backend/ ./

# ---------------------------------------------------------------- produção
FROM base AS runtime
RUN groupadd --system app && useradd --system --gid app --home /app app
COPY --from=deps /opt/venv /opt/venv
COPY backend/ ./
RUN DJANGO_SETTINGS_MODULE=config.settings.test python manage.py collectstatic --noinput >/dev/null
# Só usada com arquivos no disco (homologação, ADR-0058): o volume herda o dono desta pasta.
RUN install -d -o app -g app /dados/arquivos
USER app
EXPOSE 8000
# Endereço, processos e coleta de lixo: backend/gunicorn.conf.py.
CMD ["gunicorn", "config.wsgi:application"]
