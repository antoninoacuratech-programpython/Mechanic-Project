"""Conteúdo dos e-mails de conta (português; texto simples na v1)."""

from django.conf import settings


def password_reset(*, first_name: str, link: str) -> tuple[str, str]:
    subject = "SysMach — Redefinir palavra-passe"
    body = (
        f"Olá {first_name or ''},\n\n"
        "Recebemos um pedido para redefinir a palavra-passe da sua conta SysMach.\n"
        f"Para escolher uma nova palavra-passe, abra este endereço (válido durante "
        f"{settings.PASSWORD_RESET_TIMEOUT // 60} minutos):\n\n{link}\n\n"
        "Se não fez este pedido, ignore esta mensagem: a sua palavra-passe não foi alterada.\n\n"
        "Equipa SysMach"
    )
    return subject, body


def invitation(*, company: str, role: str, inviter: str, link: str) -> tuple[str, str]:
    subject = f"SysMach — Convite para {company}"
    body = (
        "Olá,\n\n"
        f"{inviter} convidou-o para a equipa de {company} no SysMach, "
        f"com o perfil {role}.\n\n"
        f"Para aceitar, abra este endereço (válido durante "
        f"{settings.INVITATION_VALIDITY_HOURS} horas):\n\n{link}\n\n"
        "Se não esperava este convite, ignore esta mensagem.\n\n"
        "Equipa SysMach"
    )
    return subject, body
