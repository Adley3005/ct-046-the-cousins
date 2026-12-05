# Imagen única: la web compilada (React) + la API (FastAPI) en el mismo origen.
# Sin secretos: GROQ_API_KEY y LLM_PROVIDER se cargan como variables de entorno en Render.

# --- Etapa 1: compilar el frontend ---
FROM node:22-slim AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# Clave del mapa de Google: Render pasa las variables de entorno como build args. Va en el JS (es pública por
# diseño) y se protege restringiéndola por dominio en Google Cloud. Sin ella, el lote se marca con coordenadas.
ARG VITE_GOOGLE_MAPS_API_KEY=""
ARG VITE_GOOGLE_MAPS_MAP_ID=""
RUN npm run build

# --- Etapa 2: backend Python que sirve la API (/ y /api) y frontend/dist ---
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app backend/app
COPY backend/scraper backend/scraper
COPY backend/certs backend/certs
# Base de normas (datos públicos), ratios de presupuesto y distritos
COPY kb/normas.sqlite kb/normas_manifest.json kb/
COPY kb/presupuesto kb/presupuesto
COPY kb/suelos kb/suelos
# Guía de trámites (pestaña Trámites, /api/guia)
COPY kb/guia kb/guia
# Caché de GEOCATMIN (respaldo si el servicio cae), noticias y trazas/ejemplos guardados
COPY cache cache
COPY data data
COPY mock mock
COPY --from=web /app/frontend/dist frontend/dist
# data/: el scraper reescribe news.jsonl y guarda su estado (POST /news/refresh y NEWS_REFRESH_MIN)
RUN mkdir -p out && useradd --create-home app && chown -R app /app/out /app/cache /app/data
USER app
WORKDIR /app/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/health', timeout=4)"
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
