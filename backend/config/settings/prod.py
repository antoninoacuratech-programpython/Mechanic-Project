"""Definições de produção (endurecimento completo na Fase 7)."""

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import DATABASES, REST_FRAMEWORK, SECRET_KEY, SIMPLE_JWT, SPECTACULAR_SETTINGS, env

if DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3":
    raise ImproperlyConfigured("Produção exige PostgreSQL; SQLite é só para desenvolvimento.")

# Chave própria para os JWT: comprometer uma não compromete a outra.
if not env("JWT_SIGNING_KEY", default="") or SIMPLE_JWT["SIGNING_KEY"] == SECRET_KEY:
    raise ImproperlyConfigured(
        "JWT_SIGNING_KEY é obrigatório em produção e diferente da SECRET_KEY."
    )

# Atrás do Nginx: 1 proxy de confiança (o Nginx acrescenta o IP real ao X-Forwarded-For).
TRUSTED_PROXY_COUNT = env.int("TRUSTED_PROXY_COUNT", default=1)
REST_FRAMEWORK["NUM_PROXIES"] = TRUSTED_PROXY_COUNT

# Admin do Django num caminho não previsível (ex.: DJANGO_ADMIN_URL=gestao-7f3k/).
DJANGO_ADMIN_URL = env("DJANGO_ADMIN_URL", default="admin/")

DEBUG = False

# ADR-0015: o modo sem Redis é exclusivo do desenvolvimento local.
if not env("REDIS_URL", default=""):
    raise ImproperlyConfigured("REDIS_URL é obrigatório em produção.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False)
SECURE_HSTS_PRELOAD = env.bool("DJANGO_SECURE_HSTS_PRELOAD", default=False)
SESSION_COOKIE_HTTPONLY = True
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"

# Documentação OpenAPI apenas para utilizadores staff autenticados no admin.
SPECTACULAR_SETTINGS["SERVE_PERMISSIONS"] = ["rest_framework.permissions.IsAdminUser"]
SPECTACULAR_SETTINGS["SERVE_AUTHENTICATION"] = [
    "rest_framework.authentication.SessionAuthentication",
]

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = True
