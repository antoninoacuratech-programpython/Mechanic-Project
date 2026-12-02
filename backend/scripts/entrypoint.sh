#!/bin/sh
# Ponto de entrada do contentor backend.
#   entrypoint.sh runserver  -> desenvolvimento (migrate + runserver)
#   entrypoint.sh gunicorn   -> produção (migrations correm num passo de release separado)
set -eu

case "${1:-}" in
  runserver)
    python manage.py migrate --noinput
    exec python manage.py runserver 0.0.0.0:8000
    ;;
  gunicorn)
    exec gunicorn config.wsgi:application \
      --bind 0.0.0.0:8000 \
      --workers "${GUNICORN_WORKERS:-3}" \
      --access-logfile -
    ;;
  *)
    exec "$@"
    ;;
esac
