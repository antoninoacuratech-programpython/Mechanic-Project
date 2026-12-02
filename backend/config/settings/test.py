"""Definições para a suite de testes.

Os testes usam PostgreSQL (08_TESTING_STRATEGY.md §5), nunca SQLite.
"""

import environ

from .base import *  # noqa: F403
from .base import env

DEBUG = False

# Servidor PostgreSQL dos testes (ADR-0017). Se TEST_DATABASE_URL estiver
# definido, os testes usam-no em vez de DATABASE_URL — tipicamente um
# PostgreSQL local, sem depender da internet. O pytest-django cria e apaga
# a base de dados "test_<nome>" nesse servidor; o utilizador precisa de
# permissão para criar bases de dados.
_test_database_url = env("TEST_DATABASE_URL", default="")
if _test_database_url:
    _config = environ.Env.db_url_config(_test_database_url)
    DATABASES = {
        "default": {
            **_config,
            "CONN_MAX_AGE": 0,
            # `connect_timeout` só existe no PostgreSQL. SQLite serve apenas para uma
            # verificação rápida local; a referência continua a ser o PostgreSQL.
            "OPTIONS": {"connect_timeout": 5} if "postgresql" in _config["ENGINE"] else {},
        }
    }

# Hash rápido apenas nos testes.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Cache em memória: os testes não dependem de um Redis em execução.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
