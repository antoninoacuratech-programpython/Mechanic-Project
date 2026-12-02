"""Aplicação Celery (tarefas assíncronas e agendadas).

Regra multi-tenant (06_SECURITY.md, T9): todas as tarefas que tocam em dados
de uma empresa recebem `tenant_id` explícito como argumento.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("mecanicapro")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
