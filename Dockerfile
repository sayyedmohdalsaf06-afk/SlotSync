FROM node:22-alpine AS web
WORKDIR /frontend
COPY frontend/package*.json ./
RUN --mount=type=secret,id=ca_bundle NODE_EXTRA_CA_CERTS=/run/secrets/ca_bundle npm ci
COPY frontend/ ./
ARG VITE_GOOGLE_CLIENT_ID
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
COPY backend/ ./
RUN --mount=type=secret,id=ca_bundle if [ -f /run/secrets/ca_bundle ]; then export SSL_CERT_FILE=/run/secrets/ca_bundle; fi; uv sync --locked --no-dev
COPY --from=web /frontend/dist /app/static
COPY scripts/container_app.py ./
CMD ["sh","-ec","uv run --no-dev alembic upgrade head && uv run --no-dev uvicorn container_app:app --host 0.0.0.0 --port 3000"]
