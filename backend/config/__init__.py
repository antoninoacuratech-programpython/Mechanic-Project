"""Configuração do projecto Django SysMach.

A aplicação Celery é importada aqui para que as tarefas `@shared_task`
fiquem registadas quando o Django arranca.
"""

from .celery import app as celery_app

__all__ = ("celery_app",)
