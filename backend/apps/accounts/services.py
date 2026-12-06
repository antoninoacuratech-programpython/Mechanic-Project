import uuid
from dataclasses import dataclass

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import serializers, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.audit import audit, client_ip
from apps.core.exceptions import DomainError

from . import emails, lockout
from .models import Role, User, normalize_email
from .tokens import CLAIM_CLIENT, CLAIM_TOKEN_VERSION, ClientType, IssuedTokens, issue_tokens

_INVALID_CREDENTIALS = "E-mail ou palavra-passe incorrectos."
_SESSION_EXPIRED = "A sua sessão expirou. Inicie sessão novamente."
_SESSION_REVOKED = "A sua sessão foi terminada. Inicie sessão novamente."


def create_user(
    *,
    email: str,
    password: str | None = None,
    role: str = Role.RECEPTIONIST,
    first_name: str = "",
    last_name: str = "",
    phone: str = "",
) -> User:
    email = normalize_email(email)
    if role not in Role.values:
        raise DomainError("Perfil inválido.", code="INVALID_ROLE", status_code=400)
    if User.objects.filter(email=email).exists():
        raise DomainError("Já existe um utilizador com este e-mail.", code="USER_EMAIL_EXISTS")
    return User.objects.create_user(
        email=email,
        password=password,
        role=role,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        phone=phone.strip(),
    )


# --- Sessões -------------------------------------------------------------------------


@dataclass(frozen=True)
class SessionResult:
    user: User
    tokens: IssuedTokens


def ensure_token_version(user: User, token_version: object) -> None:
    """Rejeita tokens emitidos antes de a sessão ter sido revogada."""
    if token_version != user.token_version:
        raise AuthenticationFailed(_SESSION_REVOKED, code="SESSION_REVOKED")


def _authenticate_credentials(email: str, password: str) -> User:
    # O ModelBackend rejeita utilizadores inactivos e executa o hash mesmo para
    # e-mails inexistentes (tempo de resposta semelhante: não revela contas).
    user = authenticate(username=email, password=password)
    if user is None:
        raise AuthenticationFailed(_INVALID_CREDENTIALS, code="INVALID_CREDENTIALS")
    return user


def login(
    *, email: str, password: str, client: str = ClientType.WEB, request=None
) -> SessionResult:
    """Inicia sessão. Bloqueio após tentativas falhadas e auditoria."""
    ip = client_ip(request)
    lockout.ensure_not_locked(email, ip)
    try:
        user = _authenticate_credentials(email, password)
    except AuthenticationFailed:
        lockout.register_failure(email, ip)
        audit("auth.login_failed", request=request, changes={"email": normalize_email(email)})
        raise
    lockout.reset(email, ip)

    User.objects.filter(pk=user.pk).update(last_login=timezone.now())
    audit("auth.login", request=request, actor=user, changes={"client": client})
    return SessionResult(user=user, tokens=issue_tokens(user, client))


def refresh_session(*, raw_refresh: str) -> SessionResult:
    """Rotação do refresh token.

    O token usado fica na blacklist. Uma segunda utilização do mesmo token
    (repetição ou roubo) é rejeitada, mesmo em pedidos simultâneos: o registo
    do token é bloqueado (`SELECT … FOR UPDATE`) durante a verificação — e
    termina todas as sessões do utilizador (detecção de reutilização).
    """
    try:
        old = RefreshToken(raw_refresh)  # assinatura, expiração e blacklist
    except TokenError as exc:
        _detect_refresh_reuse(raw_refresh)
        raise AuthenticationFailed(_SESSION_EXPIRED, code="TOKEN_NOT_VALID") from exc

    user = User.objects.filter(id=old.get("user_id"), is_active=True).first()
    if user is None:
        raise AuthenticationFailed(_SESSION_EXPIRED, code="TOKEN_NOT_VALID")
    ensure_token_version(user, old.get(CLAIM_TOKEN_VERSION))
    client = old.get(CLAIM_CLIENT) or ClientType.WEB

    with transaction.atomic():
        # `of=("self",)`: o modelo do SimpleJWT ordena por utilizador (join opcional)
        # e o PostgreSQL não permite FOR UPDATE do lado anulável de um join.
        outstanding = (
            OutstandingToken.objects.select_for_update(of=("self",))
            .filter(jti=old["jti"])
            .order_by()
            .first()
        )
        if outstanding is None:
            raise AuthenticationFailed(_SESSION_EXPIRED, code="TOKEN_NOT_VALID")
        previous = BlacklistedToken.objects.filter(token=outstanding).first()
        if previous is None:
            BlacklistedToken.objects.create(token=outstanding)
    if previous is not None:
        if _beyond_grace(previous):
            _revoke_after_reuse(user)
        raise AuthenticationFailed(_SESSION_EXPIRED, code="TOKEN_NOT_VALID")

    return SessionResult(user=user, tokens=issue_tokens(user, client))


# Dois separadores do browser podem renovar a sessão no mesmo instante com o mesmo
# cookie: dentro desta margem a repetição é só recusada, sem terminar as sessões.
REFRESH_REUSE_GRACE_SECONDS = 30


def _beyond_grace(blacklisted: BlacklistedToken) -> bool:
    age = (timezone.now() - blacklisted.blacklisted_at).total_seconds()
    return age > REFRESH_REUSE_GRACE_SECONDS


def _revoke_after_reuse(user: User) -> None:
    """Um refresh já rodado foi apresentado de novo: o token foi copiado (roubo) ou
    há um ataque de repetição. Como não se sabe qual das partes é a legítima,
    terminam-se todas as sessões do utilizador (OWASP: refresh token reuse detection)."""
    revoke_all_sessions(user)
    audit("auth.refresh_reuse", actor=user)


def _detect_refresh_reuse(raw_refresh: str) -> None:
    """Token rejeitado: se a assinatura é válida e o token já está na blacklist,
    é uma reutilização — não apenas um token expirado ou mal formado."""
    from rest_framework_simplejwt.state import token_backend

    try:
        payload = token_backend.decode(raw_refresh, verify=True)  # assinatura + expiração
    except Exception:
        return
    if payload.get("token_type") != "refresh" or not payload.get("jti"):
        return
    blacklisted = BlacklistedToken.objects.filter(token__jti=payload["jti"]).first()
    if blacklisted is None or not _beyond_grace(blacklisted):
        return
    user = User.objects.filter(id=payload.get("user_id")).first()
    if user is not None:
        _revoke_after_reuse(user)


def logout(*, raw_refresh: str | None) -> None:
    """Termina a sessão. Idempotente: token inválido é ignorado."""
    if not raw_refresh:
        return
    try:
        RefreshToken(raw_refresh).blacklist()
    except TokenError:
        return


def revoke_all_sessions(user: User) -> None:
    """Invalida imediatamente todos os tokens do utilizador."""
    User.objects.filter(pk=user.pk).update(token_version=F("token_version") + 1)
    user.refresh_from_db(fields=["token_version"])


# --- Palavra-passe ---------------------------


def _send_email(to: str, subject: str, body: str) -> None:
    from .tasks import send_account_email

    # Só depois do commit: nunca enviar e-mails de operações que falharam.
    transaction.on_commit(lambda: send_account_email.delay(to, subject, body))


def _validate_new_password(
    password: str, user: User | None = None, *, field: str = "new_password"
) -> None:
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({field: list(exc.messages)}) from exc


def request_password_reset(*, email: str, request=None) -> None:
    """Envia o e-mail de recuperação, se a conta existir e estiver activa.

    A resposta da API é sempre igual (204), exista ou não a conta: não revela
    que e-mails estão registados.
    """
    user = User.objects.filter(email=normalize_email(email), is_active=True).first()
    if user is None or not user.has_usable_password():
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"
    subject, body = emails.password_reset(first_name=user.first_name, link=link)
    _send_email(user.email, subject, body)
    audit("auth.password_reset_requested", request=request, actor=user, entity=user)


def _user_from_uid(uid: str) -> User | None:
    try:
        pk = force_str(urlsafe_base64_decode(uid))
        return User.objects.filter(pk=uuid.UUID(pk), is_active=True).first()
    except (ValueError, TypeError, OverflowError):
        return None


@transaction.atomic
def reset_password(*, uid: str, token: str, new_password: str, request=None) -> None:
    """Redefine a palavra-passe com o token do e-mail e termina todas as sessões.

    Uso único: o token do Django deixa de ser válido quando a palavra-passe muda.
    """
    user = _user_from_uid(uid)
    if user is None or not default_token_generator.check_token(user, token):
        raise DomainError(
            "O endereço de recuperação é inválido ou expirou. Peça um novo.",
            code="RESET_TOKEN_INVALID",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    _validate_new_password(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    revoke_all_sessions(user)
    audit("auth.password_reset", request=request, actor=user, entity=user)


@transaction.atomic
def change_password(*, user: User, current_password: str, new_password: str, request=None) -> None:
    """Altera a palavra-passe e termina TODAS as sessões (incluindo a actual)."""
    if not user.check_password(current_password):
        raise serializers.ValidationError(
            {"current_password": ["A palavra-passe actual está incorrecta."]}
        )
    _validate_new_password(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    revoke_all_sessions(user)
    audit("auth.password_changed", request=request, actor=user, entity=user)


# --- Equipa (o Administrador cria e gere os utilizadores) -----------------------------


def _ensure_not_last_admin(target: User) -> None:
    """A oficina tem de manter pelo menos um Administrador activo."""
    if (
        target.role == Role.ADMIN
        and target.is_active
        and not User.objects.filter(role=Role.ADMIN, is_active=True).exclude(pk=target.pk).exists()
    ):
        raise DomainError(
            "A oficina tem de ter pelo menos um Administrador activo.", code="LAST_ADMIN"
        )


# Perfis que só o Administrador pode atribuir ou gerir.
_ADMIN_ONLY_ROLES = frozenset({Role.ADMIN, Role.MANAGER})


def _ensure_can_manage_role(actor: User | None, role: str) -> None:
    """O Gerente gere a equipa, mas não Administradores nem outros Gerentes."""
    if actor is not None and actor.role != Role.ADMIN and role in _ADMIN_ONLY_ROLES:
        raise DomainError(
            "Só o Administrador pode gerir Administradores e Gerentes.",
            code="ROLE_NOT_ALLOWED",
            status_code=403,
        )


@transaction.atomic
def create_member(
    *,
    email: str,
    password: str,
    role: str,
    first_name: str = "",
    last_name: str = "",
    phone: str = "",
    discount_limit=None,
    actor: User | None = None,
    request=None,
) -> User:
    """Cria um utilizador com acesso imediato (sem convite)."""
    if role not in Role.values:
        raise DomainError("Perfil inválido.", code="INVALID_ROLE", status_code=400)
    _ensure_can_manage_role(actor, role)
    _validate_new_password(password, field="password")
    user = create_user(
        email=email,
        password=password,
        role=role,
        first_name=first_name,
        last_name=last_name,
        phone=phone,
    )
    if discount_limit is not None:
        user.discount_limit = discount_limit
        user.save(update_fields=["discount_limit", "updated_at"])
    audit("member.created", request=request, entity=user, changes={"role": role})
    return user


@transaction.atomic
def update_member(*, actor: User, target: User, request=None, **data) -> User:
    _ensure_can_manage_role(actor, target.role)
    changes: dict = {}
    role = data.pop("role", None)
    if role is not None and role != target.role:
        if role not in Role.values:
            raise DomainError("Perfil inválido.", code="INVALID_ROLE", status_code=400)
        if target.pk == actor.pk:
            raise DomainError("Não pode alterar o seu próprio perfil.", code="SELF_MODIFICATION")
        _ensure_can_manage_role(actor, role)
        _ensure_not_last_admin(target)
        changes["role"] = {"from": target.role, "to": role}
        target.role = role
    limit = data.get("discount_limit")
    if limit is not None and limit != target.discount_limit:
        changes["discount_limit"] = {"from": str(target.discount_limit), "to": str(limit)}
        target.discount_limit = limit
    for field in ("first_name", "last_name", "phone"):
        value = data.get(field)
        if value is not None and value.strip() != getattr(target, field):
            changes[field] = value.strip()
            setattr(target, field, value.strip())
    password = data.get("password")
    if password:
        _validate_new_password(password, target, field="password")
        target.set_password(password)
        changes["password"] = "***"  # noqa: S105 — marcador de auditoria, não um segredo
    if changes:
        target.save()
        if password or "role" in changes:
            revoke_all_sessions(target)
        audit("member.changed", request=request, entity=target, changes=changes)
    return target


@transaction.atomic
def set_member_active(*, actor: User, target: User, active: bool, request=None) -> User:
    """Desactivar termina de imediato todas as sessões do utilizador."""
    if target.pk == actor.pk:
        raise DomainError("Não pode alterar o seu próprio estado.", code="SELF_MODIFICATION")
    _ensure_can_manage_role(actor, target.role)
    if target.is_active == active:
        return target
    if not active:
        _ensure_not_last_admin(target)
    target.is_active = active
    target.save(update_fields=["is_active", "updated_at"])
    if not active:
        revoke_all_sessions(target)
    audit("member.activated" if active else "member.deactivated", request=request, entity=target)
    return target
