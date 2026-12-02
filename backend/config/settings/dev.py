"""Definições de desenvolvimento local."""

from .base import *  # noqa: F403
from .base import REST_FRAMEWORK, env

DEBUG = True

# Em desenvolvimento a API corre em http://; um cookie Secure não seria enviado
# por todos os browsers. Em produção é sempre Secure (base.py).
AUTH_REFRESH_COOKIE_SECURE = env.bool("AUTH_REFRESH_COOKIE_SECURE", default=False)

# API navegável apenas em desenvolvimento.
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [
    "rest_framework.renderers.JSONRenderer",
    "rest_framework.renderers.BrowsableAPIRenderer",
]

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
