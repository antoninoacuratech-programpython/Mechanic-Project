"""Dados por omissão dos diagnósticos."""


def create_default_template(sender, **kwargs) -> None:
    """Depois de `migrate`: garante a checklist "Inspecção geral" (RF-DIA-03).

    Idempotente: só cria a checklist se ainda não existir nenhuma.
    """
    from .services import ensure_default_template

    ensure_default_template()
