import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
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
from apps.subscriptions.models import LimitKey
from apps.subscriptions.services import ensure_within_limit
from apps.tenants.models import Tenant

from . import emails, lockout, selectors
from .models import (
    COMPANY_WIDE_ROLES,
    ROLE_LEVEL,
    STAFF_ROLES,
    Invitation,
    Membership,
    Role,
    User,
    normalize_email,
)
from .tokens import (
    CLAIM_CLIENT,
    CLAIM_MEMBERSHIP,
    CLAIM_TOKEN_VERSION,
    ClientType,
    IssuedTokens,
    issue_tokens,
)

_INVALID_CREDENTIALS = "E-mail ou palavra-passe incorrectos."
_SESSION_EXPIRED = "A sua sessão expirou. Inicie sessão novamente."
_SESSION_REVOKED = "A sua sessão foi terminada. Inicie sessão novamente."


def create_user(
    *,
    email: str,
    password: str | None = None,
    first_name: str = "",
    last_name: str = "",
    phone: str = "",
) -> User:
    email = normalize_email(email)
    if User.objects.filter(email=email).exists():
        raise DomainError("Já existe um utilizador com este e-mail.", code="USER_EMAIL_EXISTS")
    return User.objects.create_user(
        email=email,
        password=password,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        phone=phone.strip(),
    )


def add_membership(
    *,
    tenant: Tenant,
    user: User,
    role: str,
    all_workshops: bool | None = None,
) -> Membership:
    """Associa um utilizador a uma empresa com um perfil (ADR-0005)."""
    if role not in Role.values:
        raise DomainError("Perfil inválido.", code="INVALID_ROLE", status_code=400)
    if user.is_platform_admin:
        raise DomainError(
            "O Super Administrador da plataforma não pode pertencer a uma empresa.",
            code="PLATFORM_ADMIN_MEMBERSHIP",
        )
    if Membership.objects.filter(tenant=tenant, user=user).exists():
        raise DomainError(
            "O utilizador já está associado a esta empresa.", code="MEMBERSHIP_EXISTS"
        )
    if (
        role in STAFF_ROLES
        and Membership.objects.filter(user=user, is_active=True)
        .exclude(role=Role.CUSTOMER)
        .exists()
    ):
        raise DomainError(
            "O utilizador já pertence à equipa de outra empresa.",
            code="STAFF_MEMBERSHIP_EXISTS",
        )
    if role in STAFF_ROLES:
        # Limite de utilizadores do plano (RF-SUB-03); clientes não contam.
        ensure_within_limit(tenant=tenant, key=LimitKey.USERS)

    if all_workshops is None:
        all_workshops = role in COMPANY_WIDE_ROLES
    # A verificação acima pode perder uma corrida entre pedidos simultâneos;
    # as constraints da BD são a garantia final.
    try:
        with transaction.atomic():
            return Membership.objects.create(
                tenant=tenant, user=user, role=role, all_workshops=all_workshops
            )
    except IntegrityError as exc:
        raise DomainError(
            "Não foi possível criar o vínculo: conflito com um vínculo existente.",
            code="MEMBERSHIP_CONFLICT",
        ) from exc


# --- Sessões (Tarefa 2.2) ------------------------------------------------------


@dataclass(frozen=True)
class SessionResult:
    user: User
    membership: Membership | None
    tokens: IssuedTokens

    @property
    def requires_tenant_selection(self) -> bool:
        return self.membership is None and not self.user.is_platform_admin


def _tenant_suspended() -> DomainError:
    return DomainError(
        "A empresa está suspensa ou cancelada. Contacte o suporte SysMach.",
        code="TENANT_SUSPENDED",
        status_code=status.HTTP_403_FORBIDDEN,
    )


def ensure_token_version(user: User, token_version: object) -> None:
    """Rejeita tokens emitidos antes de a sessão ter sido revogada."""
    if token_version != user.token_version:
        raise AuthenticationFailed(_SESSION_REVOKED, code="SESSION_REVOKED")


def resolve_session_membership(user: User, membership_id: object) -> Membership | None:
    """Valida, contra a BD, a membership indicada num token.

    Nunca confia no token: a membership tem de existir, pertencer ao
    utilizador, estar activa e a empresa tem de poder operar.
    """
    if membership_id is None:
        return None
    try:
        membership_uuid = uuid.UUID(str(membership_id))
    except ValueError as exc:
        raise AuthenticationFailed(_SESSION_REVOKED, code="MEMBERSHIP_REVOKED") from exc

    membership = (
        Membership.objects.select_related("tenant")
        .filter(id=membership_uuid, user=user, is_active=True)
        .first()
    )
    if membership is None:
        raise AuthenticationFailed(_SESSION_REVOKED, code="MEMBERSHIP_REVOKED")
    if not membership.tenant.is_operational:
        raise _tenant_suspended()
    return membership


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
    """Inicia sessão (UC-02).

    Com exactamente uma empresa utilizável, a sessão fica logo associada a
    ela; com várias, o cliente tem de escolher (`select_tenant`).
    Bloqueio após tentativas falhadas (RF-ACC-09) e auditoria (RF-AUD-01).
    """
    ip = client_ip(request)
    lockout.ensure_not_locked(email, ip)
    try:
        user = _authenticate_credentials(email, password)
    except AuthenticationFailed:
        lockout.register_failure(email, ip)
        audit("auth.login_failed", request=request, changes={"email": normalize_email(email)})
        raise
    lockout.reset(email, ip)

    membership: Membership | None = None
    if not user.is_platform_admin:
        active = list(selectors.memberships_for_user(user))
        usable = [m for m in active if m.tenant.is_operational]
        if not active:
            raise DomainError(
                "A sua conta não está associada a nenhuma empresa.",
                code="NO_MEMBERSHIP",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if not usable:
            raise _tenant_suspended()
        if len(usable) == 1:
            membership = usable[0]

    User.objects.filter(pk=user.pk).update(last_login=timezone.now())
    audit(
        "auth.login",
        request=request,
        actor=user,
        tenant=membership.tenant if membership else None,
        changes={"client": client},
    )
    return SessionResult(
        user=user, membership=membership, tokens=issue_tokens(user, membership, client)
    )


def select_tenant(
    *, user: User, membership_id: uuid.UUID, client: str, previous_refresh: str | None = None
) -> SessionResult:
    """Associa a sessão a uma das empresas do próprio utilizador."""
    membership = (
        Membership.objects.select_related("tenant")
        .filter(id=membership_id, user=user, is_active=True)
        .first()
    )
    if membership is None:
        # 404 e não 403: não revela vínculos de outros utilizadores.
        raise DomainError(
            "Empresa não encontrada.",
            code="MEMBERSHIP_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if not membership.tenant.is_operational:
        raise _tenant_suspended()

    if previous_refresh:
        logout(raw_refresh=previous_refresh)
    return SessionResult(
        user=user, membership=membership, tokens=issue_tokens(user, membership, client)
    )


def refresh_session(*, raw_refresh: str) -> SessionResult:
    """Rotação do refresh token (RF-ACC-02).

    O token usado fica na blacklist. Uma segunda utilização do mesmo token
    (repetição ou roubo) é rejeitada, mesmo em pedidos simultâneos: o registo
    do token é bloqueado (`SELECT … FOR UPDATE`) durante a verificação.
    """
    try:
        old = RefreshToken(raw_refresh)  # assinatura, expiração e blacklist
    except TokenError as exc:
        raise AuthenticationFailed(_SESSION_EXPIRED, code="TOKEN_NOT_VALID") from exc

    user = User.objects.filter(id=old.get("user_id"), is_active=True).first()
    if user is None:
        raise AuthenticationFailed(_SESSION_EXPIRED, code="TOKEN_NOT_VALID")
    ensure_token_version(user, old.get(CLAIM_TOKEN_VERSION))
    membership = resolve_session_membership(user, old.get(CLAIM_MEMBERSHIP))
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
        if outstanding is None or BlacklistedToken.objects.filter(token=outstanding).exists():
            raise AuthenticationFailed(_SESSION_EXPIRED, code="TOKEN_NOT_VALID")
        BlacklistedToken.objects.create(token=outstanding)

    return SessionResult(
        user=user, membership=membership, tokens=issue_tokens(user, membership, client)
    )


def logout(*, raw_refresh: str | None) -> None:
    """Termina a sessão (RF-ACC-03). Idempotente: token inválido é ignorado."""
    if not raw_refresh:
        return
    try:
        RefreshToken(raw_refresh).blacklist()
    except TokenError:
        return


def revoke_all_sessions(user: User) -> None:
    """Invalida imediatamente todos os tokens do utilizador (RF-ACC-06).

    Usado ao desactivar o utilizador e ao alterar a palavra-passe (Tarefa 2.5).
    """
    User.objects.filter(pk=user.pk).update(token_version=F("token_version") + 1)
    user.refresh_from_db(fields=["token_version"])


# --- Palavra-passe (RF-ACC-04, RF-ACC-07 — Tarefa 2.5) ---------------------------


def _send_email(to: str, subject: str, body: str) -> None:
    from .tasks import send_account_email

    # Só depois do commit: nunca enviar e-mails de operações que falharam.
    transaction.on_commit(lambda: send_account_email.delay(to, subject, body))


def _validate_new_password(password: str, user: User | None = None) -> None:
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({"new_password": list(exc.messages)}) from exc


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


# --- Hierarquia de perfis ------------------------------------------------------------


def can_assign_role(actor: Membership, role: str) -> bool:
    """O perfil a atribuir tem de estar abaixo do do autor.

    Excepção: o Proprietário pode nomear Proprietários. Perfis de cliente não
    se atribuem por esta via (portal do cliente, Fase 6).
    """
    if role == Role.CUSTOMER or role not in ROLE_LEVEL:
        return False
    if actor.role == Role.OWNER:
        return True
    return ROLE_LEVEL[role] < ROLE_LEVEL[actor.role]


def can_manage_member(actor: Membership, target: Membership) -> bool:
    if actor.role == Role.OWNER:
        return True
    return ROLE_LEVEL[target.role] < ROLE_LEVEL[actor.role]


def _role_not_allowed() -> DomainError:
    return DomainError(
        "Não pode atribuir ou gerir este perfil.",
        code="ROLE_NOT_ALLOWED",
        status_code=status.HTTP_403_FORBIDDEN,
    )


def _ensure_not_last_owner(target: Membership) -> None:
    others = (
        Membership.objects.filter(tenant_id=target.tenant_id, role=Role.OWNER, is_active=True)
        .exclude(pk=target.pk)
        .exists()
    )
    if target.role == Role.OWNER and target.is_active and not others:
        raise DomainError(
            "A empresa tem de ter pelo menos um Proprietário activo.", code="LAST_OWNER"
        )


def _ensure_no_other_staff_membership(user: User, exclude_pk=None) -> None:
    queryset = Membership.objects.filter(user=user, is_active=True).exclude(role=Role.CUSTOMER)
    if exclude_pk:
        queryset = queryset.exclude(pk=exclude_pk)
    if queryset.exists():
        raise DomainError(
            "Este utilizador já pertence à equipa de outra empresa.",
            code="STAFF_MEMBERSHIP_EXISTS",
        )


# --- Convites (RF-ACC-05) ----------------------------------------------------------


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _invitation_invalid() -> DomainError:
    return DomainError(
        "O convite é inválido, expirou ou já foi utilizado.",
        code="INVITATION_INVALID",
        status_code=status.HTTP_400_BAD_REQUEST,
    )


@transaction.atomic
def invite(
    *,
    actor: Membership,
    email: str,
    role: str,
    all_workshops: bool | None = None,
    request=None,
) -> Invitation:
    """Convite feito por um membro da empresa (hierarquia de perfis aplicada)."""
    if not can_assign_role(actor, role):
        raise _role_not_allowed()
    return _create_invitation(
        tenant=actor.tenant,
        email=email,
        role=role,
        all_workshops=all_workshops,
        inviter=actor.user,
        request=request,
    )


@transaction.atomic
def invite_owner(*, tenant: Tenant, email: str, inviter: User, request=None) -> Invitation:
    """Convite do Proprietário feito pelo Super Administrador (UC-01, após a adesão).

    É a única forma de uma empresa nova ganhar o primeiro utilizador.
    """
    if not inviter.is_platform_admin:
        raise _role_not_allowed()
    if not tenant.is_operational:
        raise _tenant_suspended()
    return _create_invitation(
        tenant=tenant,
        email=email,
        role=Role.OWNER,
        all_workshops=True,
        inviter=inviter,
        request=request,
    )


def _create_invitation(
    *,
    tenant: Tenant,
    email: str,
    role: str,
    all_workshops: bool | None,
    inviter: User,
    request=None,
) -> Invitation:
    email = normalize_email(email)
    if Membership.objects.filter(tenant=tenant, user__email=email, is_active=True).exists():
        raise DomainError("Este utilizador já faz parte da equipa.", code="ALREADY_MEMBER")
    existing_user = User.objects.filter(email=email).first()
    if existing_user is not None:
        _ensure_no_other_staff_membership(existing_user)
    ensure_within_limit(tenant=tenant, key=LimitKey.USERS)

    # Um novo convite substitui o pendente anterior para o mesmo e-mail.
    Invitation.objects.filter(
        tenant=tenant, email=email, accepted_at__isnull=True, revoked_at__isnull=True
    ).update(revoked_at=timezone.now())

    raw_token = secrets.token_urlsafe(32)
    invitation = Invitation.objects.create(
        tenant=tenant,
        email=email,
        role=role,
        all_workshops=role in COMPANY_WIDE_ROLES if all_workshops is None else all_workshops,
        token_hash=_hash_token(raw_token),
        expires_at=timezone.now() + timedelta(hours=settings.INVITATION_VALIDITY_HOURS),
        invited_by=inviter,
    )
    link = f"{settings.FRONTEND_URL}/accept-invite?token={raw_token}"
    subject, body = emails.invitation(
        company=tenant.trade_name,
        role=invitation.get_role_display(),
        inviter=inviter.full_name,
        link=link,
    )
    _send_email(email, subject, body)
    # Só em desenvolvimento: permite testar sem servidor de e-mail. Nunca em produção.
    invitation.dev_link = link if settings.DEBUG else None
    audit(
        "invitation.created",
        request=request,
        tenant=tenant,
        entity=invitation,
        changes={"email": email, "role": role},
    )
    return invitation


def revoke_invitation(*, invitation: Invitation, request=None) -> Invitation:
    if invitation.status != "PENDENTE":
        raise DomainError(
            "Só é possível revogar convites pendentes.", code="INVITATION_NOT_PENDING"
        )
    invitation.revoked_at = timezone.now()
    invitation.save(update_fields=["revoked_at", "updated_at"])
    audit("invitation.revoked", request=request, tenant=invitation.tenant, entity=invitation)
    return invitation


def get_pending_invitation(raw_token: str) -> Invitation:
    invitation = (
        Invitation.objects.select_related("tenant")
        .filter(token_hash=_hash_token(raw_token or ""))
        .first()
    )
    if invitation is None or invitation.status != "PENDENTE":
        raise _invitation_invalid()
    if not invitation.tenant.is_operational:
        raise _tenant_suspended()
    return invitation


@transaction.atomic
def accept_invitation(
    *,
    token: str,
    password: str,
    first_name: str = "",
    last_name: str = "",
    client: str = ClientType.WEB,
    request=None,
) -> SessionResult:
    """Aceita o convite e inicia sessão na empresa (UC-03).

    - E-mail sem conta: cria a conta com a palavra-passe escolhida.
    - E-mail com conta: exige a palavra-passe actual dessa conta (prova de posse).
    """
    pending = get_pending_invitation(token)
    # Bloqueia o convite: dois pedidos simultâneos não o usam duas vezes.
    invitation = Invitation.objects.select_for_update(of=("self",)).get(pk=pending.pk)
    if invitation.status != "PENDENTE":
        raise _invitation_invalid()

    user = User.objects.filter(email=invitation.email).first()
    if user is None:
        _validate_new_password(password)
        user = User.objects.create_user(
            email=invitation.email,
            password=password,
            first_name=first_name.strip(),
            last_name=last_name.strip(),
        )
    elif not user.is_active or not user.check_password(password):
        raise AuthenticationFailed(_INVALID_CREDENTIALS, code="INVALID_CREDENTIALS")

    membership = add_membership(
        tenant=pending.tenant,
        user=user,
        role=invitation.role,
        all_workshops=invitation.all_workshops,
    )
    invitation.accepted_at = timezone.now()
    invitation.accepted_by = user
    invitation.save(update_fields=["accepted_at", "accepted_by", "updated_at"])
    audit(
        "invitation.accepted", request=request, actor=user, tenant=pending.tenant, entity=invitation
    )
    membership = Membership.objects.select_related("tenant").get(pk=membership.pk)
    return SessionResult(
        user=user, membership=membership, tokens=issue_tokens(user, membership, client)
    )


# --- Gestão da equipa (RF-ACC-05, RF-ACC-06) ----------------------------------------


@transaction.atomic
def change_member(
    *,
    actor: Membership,
    target: Membership,
    role: str | None = None,
    all_workshops: bool | None = None,
    request=None,
) -> Membership:
    if not can_manage_member(actor, target):
        raise _role_not_allowed()
    changes: dict = {}
    if role is not None and role != target.role:
        if not can_assign_role(actor, role):
            raise _role_not_allowed()
        _ensure_not_last_owner(target)
        changes["role"] = {"from": target.role, "to": role}
        target.role = role
    if all_workshops is not None and all_workshops != target.all_workshops:
        changes["all_workshops"] = {"from": target.all_workshops, "to": all_workshops}
        target.all_workshops = all_workshops
    if changes:
        target.save()
        audit(
            "member.changed",
            request=request,
            tenant=target.tenant,
            entity=target,
            changes=changes,
        )
    return target


@transaction.atomic
def set_member_active(
    *, actor: Membership, target: Membership, active: bool, request=None
) -> Membership:
    """Desactivar invalida a sessão de imediato (a membership é relida em cada pedido)."""
    if target.pk == actor.pk:
        raise DomainError("Não pode alterar o seu próprio estado.", code="SELF_MODIFICATION")
    if not can_manage_member(actor, target):
        raise _role_not_allowed()
    if target.is_active == active:
        return target
    if not active:
        _ensure_not_last_owner(target)
    elif target.role in STAFF_ROLES:
        ensure_within_limit(tenant=target.tenant, key=LimitKey.USERS)
        _ensure_no_other_staff_membership(target.user, exclude_pk=target.pk)
    target.is_active = active
    target.save(update_fields=["is_active", "updated_at"])
    audit(
        "member.activated" if active else "member.deactivated",
        request=request,
        tenant=target.tenant,
        entity=target,
    )
    return target
