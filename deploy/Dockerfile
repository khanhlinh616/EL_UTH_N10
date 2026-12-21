# Stage 1: Build Frontend
FROM node:22-alpine AS fe-build
WORKDIR /build/fe
COPY fe/package*.json ./
RUN npm ci
COPY fe/ ./
RUN npm run build

# Stage 2: Backend Runtime
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-vie \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY be/requirements.txt ./be/requirements.txt
RUN pip install --no-cache-dir -r be/requirements.txt

COPY alembic.ini ./alembic.ini
COPY be/ ./be/
COPY scripts/ ./scripts/
COPY deploy/entrypoint.sh ./deploy/entrypoint.sh
COPY --from=fe-build /build/fe/dist ./fe/dist

RUN useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /app/data/uploads /app/data/ckpt \
    && chmod +x /app/deploy/entrypoint.sh \
    && chown -R appuser:appuser /app

USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"

CMD ["/app/deploy/entrypoint.sh"]
