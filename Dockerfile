# The devcontainer should use the developer target and run as root with podman
# or docker with user namespaces.
FROM ghcr.io/diamondlightsource/ubuntu-devcontainer:resolute AS developer

# Add any system dependencies for the developer/build environment here
RUN apt-get update -y && apt-get install -y --no-install-recommends \
    graphviz \
    && apt-get dist-clean

FROM node:26-slim AS web
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.14-slim AS backend
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev
RUN pip install --no-cache-dir uv==0.14.0
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src src
COPY README.md LICENSE ./
# The Docker context intentionally excludes Git history.
ARG SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0+local
RUN uv sync --locked --no-dev --no-editable

FROM python:3.14-slim AS runtime
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl tzdata && rm -rf /var/lib/apt/lists/*
COPY --from=backend /app/.venv .venv
ENV PATH="/app/.venv/bin:$PATH"
COPY --from=web /app/dist frontend/dist
COPY start.sh ./
COPY tests tests
ENTRYPOINT ["sh","start.sh"]
