# syntax=docker/dockerfile:1
# Imagem única para o Render: o Django serve a API e a aplicação Web (Expo) na
# mesma origem. Assim o cookie de refresh (SameSite=Strict) funciona e não há CORS.

# --- 1. Build Web do Expo ---------------------------------------------------------
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
# API na mesma origem: "/" fica vazio (a barra final é retirada) e os pedidos usam
# caminhos relativos (/api/v1/...).
ENV EXPO_PUBLIC_API_URL="/" \
    EXPO_PUBLIC_ENV=production
RUN npx expo export --platform web --output-dir dist

# --- 2. Django + Gunicorn ---------------------------------------------------------
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --home /app app

COPY backend/requirements/ requirements/
RUN pip install -r requirements/prod.txt
COPY backend/ .
COPY --from=web /web/dist /app/frontend_dist

RUN DJANGO_SECRET_KEY=build-only JWT_SIGNING_KEY=build-only-jwt \
    DATABASE_URL=postgres://x@localhost/x REDIS_URL=redis://localhost \
    DJANGO_SETTINGS_MODULE=config.settings.prod \
    python manage.py collectstatic --noinput \
    && mkdir -p media static \
    && chown -R app:app /app/media /app/static

ENV DJANGO_SETTINGS_MODULE=config.settings.prod \
    FRONTEND_DIST=/app/frontend_dist \
    PORT=10000
USER app
EXPOSE 10000

# O plano gratuito do Render não tem "pre-deploy": as migrations correm no arranque.
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT} --workers ${GUNICORN_WORKERS:-2} --timeout 60 --access-logfile -"]
