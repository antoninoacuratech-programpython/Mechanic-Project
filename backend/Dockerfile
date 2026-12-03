# syntax=docker/dockerfile:1
# Imagem do backend SysMach. Alvos: `dev` (docker-compose) e `prod`.

FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --home /app app

FROM base AS dev
COPY requirements/ requirements/
RUN pip install -r requirements/dev.txt
COPY . .
RUN sed -i 's/\r$//' scripts/entrypoint.sh && chmod +x scripts/entrypoint.sh
ENV DJANGO_SETTINGS_MODULE=config.settings.dev
USER app
EXPOSE 8000

FROM base AS prod
COPY requirements/ requirements/
RUN pip install -r requirements/prod.txt
COPY . .
RUN sed -i 's/\r$//' scripts/entrypoint.sh && chmod +x scripts/entrypoint.sh \
    && DJANGO_SECRET_KEY=build-only JWT_SIGNING_KEY=build-only-jwt \
       DATABASE_URL=postgres://x@localhost/x REDIS_URL=redis://localhost \
       DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py collectstatic --noinput \
    && chown -R app:app /app/media /app/static
ENV DJANGO_SETTINGS_MODULE=config.settings.prod
USER app
EXPOSE 8000
CMD ["/app/scripts/entrypoint.sh", "gunicorn"]
