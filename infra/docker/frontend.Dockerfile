# syntax=docker/dockerfile:1.7
# Frontend Next.js (ADR-0011/0022). Estágios: deps → dev (Compose) → build → runtime.
# Build na raiz do repositório:
#   docker build -f infra/docker/frontend.Dockerfile --target runtime -t alvorvia-web .

ARG NODE_VERSION=24-alpine

FROM node:${NODE_VERSION} AS base
ENV PNPM_HOME=/pnpm \
    PATH=/pnpm:$PATH \
    NEXT_TELEMETRY_DISABLED=1
RUN corepack enable
WORKDIR /app

FROM base AS deps
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN --mount=type=cache,id=pnpm,target=/pnpm/store pnpm install --frozen-lockfile

FROM deps AS dev
COPY frontend/ ./
# `pnpm dev` usa a porta 3010 (package.json); a imagem de produção (runtime) usa 3000.
EXPOSE 3010
CMD ["pnpm", "dev", "--hostname", "0.0.0.0"]

FROM deps AS build
COPY frontend/ ./
RUN pnpm build

FROM node:${NODE_VERSION} AS runtime
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
WORKDIR /app
RUN addgroup -S -g 10001 app && adduser -S -u 10001 -G app app
COPY --from=build --chown=app:app /app/.next/standalone ./
COPY --from=build --chown=app:app /app/.next/static ./.next/static
COPY --from=build --chown=app:app /app/public ./public
USER app
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s \
  CMD wget -qO- http://127.0.0.1:3000/api/health || exit 1
CMD ["node", "server.js"]
