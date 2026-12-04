FROM node:24-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS app
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev && uv pip install 'https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl'
COPY backend ./backend
COPY migrations ./migrations
COPY alembic.ini ./
COPY data/synthetic-v1.json ./data/synthetic-v1.json
COPY --from=frontend /build/dist ./frontend/dist
RUN mkdir /storage && chown 10001:10001 /storage
ENV EXTRACTAI_DATABASE_URL=sqlite:////storage/extractai.sqlite3 EXTRACTAI_SERVE_FRONTEND=1
USER 10001:10001
EXPOSE 8000
CMD ["/bin/sh", "-c", ".venv/bin/alembic upgrade head && exec .venv/bin/uvicorn backend.extractai.api:app --host 0.0.0.0 --port 8000"]
