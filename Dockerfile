# Сборка фронтенда
FROM node:22-alpine AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Python-образ для ETL и отчёта
FROM python:3.12-slim AS runtime
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ backend/
COPY report_server.py ./
COPY --from=frontend /build/web web/

ENV PYTHONPATH=/app/backend:/app/backend/main
ENV REPORT_HOST=0.0.0.0
ENV REPORT_PORT=8765
ENV OP_ZIP_PATH=/data/load_open_project_py.zip

EXPOSE 8765

CMD ["python", "backend/main/server.py"]
