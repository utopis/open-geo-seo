# Stage 1: Build React + Vite frontend
FROM node:22-slim AS web-builder
WORKDIR /web
COPY web/package*.json ./
RUN npm ci || npm install
COPY web/ ./
RUN npm run build

# Stage 2: Python 3.13 + uv runtime serving FastAPI + static SPA
FROM python:3.13-slim AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8104 \
    DUCKDB_PATH=/app/data/app.duckdb

RUN pip install --no-cache-dir uv

COPY pyproject.toml README.md LICENSE ./
COPY app/ ./app/
COPY models/ ./models/
COPY --from=web-builder /web/dist ./web/dist

RUN uv venv /app/.venv && \
    uv pip install --python /app/.venv/bin/python --no-cache .

RUN mkdir -p /app/data

EXPOSE 8104

CMD ["/bin/sh", "-c", "exec /app/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8104}"]
