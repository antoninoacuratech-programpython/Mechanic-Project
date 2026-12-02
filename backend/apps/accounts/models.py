"""Utilizadores e vínculos a empresas (ADR-0005)."""

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models.functions import Lower

from apps.core.models import TimeStampedModel, UUIDModel
from apps.tenants.models import TenantOwnedModel


def normalize_email(email: str) -> str:
    """E-mail sem espaços e em minúsculas: o login não distingue maiúsculas."""
    return (email or "").strip().lower()


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra_fields) -> "User":
        email = normalize_email(email)
        if not email:
            raise ValueError("O e-mail é obrigatório.")
        user = self.model(email=email, **extra_fields)
        user.set_password(password)  # None => palavra-passe inutilizável
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields) -> "User":
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("is_platform_admin", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str | None = None, **extra_fields) -> "User":
        """Super Administrador da plataforma (perfil 1). Não pertence a nenhuma empresa."""
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["is_platform_admin"] = True
        return self._create_user(email, password, **extra_fields)

    def get_by_natural_key(self, username: str) -> "User":
        return self.get(email=normalize_email(username))


class User(UUIDModel, TimeStampedModel, AbstractBaseUser, PermissionsMixin):
    email = models.EmailField("e-mail", unique=True)
    first_name = models.CharField("nome", max_length=150, blank=True)
    last_name = models.CharField("apelido", max_length=150, blank=True)
    phone = models.CharField("telefone", max_length=20, blank=True)
    is_active = models.BooleanField("activo", default=True)
    is_staff = models.BooleanField(
        "acesso ao admin Django",
        default=False,
        help_text="Apenas operadores da plataforma.",
    )
    is_platform_admin = models.BooleanField(
        "Super Administrador da plataforma",
        default=False,
        help_text="Opera a plataforma; não pertence a nenhuma empresa.",
    )
    # Incrementado ao desactivar o utilizador ou alterar a palavra-passe:
    # invalida todos os tokens emitidos antes (06_SECURITY.md §4).
    token_version = models.PositiveIntegerField(default=0, editable=False)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        verbose_name = "utilizador"
        verbose_name_plural = "utilizadores"
        ordering = ["email"]
        constraints = [
            # Defesa adicional: impede duplicados que difiram só em maiúsculas,
            # mesmo que um registo seja gravado sem passar pelo manager.
            models.UniqueConstraint(Lower("email"), name="accounts_user_email_ci_unique"),
        ]

    def __str__(self) -> str:
        return self.email

    def clean(self) -> None:
        super().clean()
        self.email = normalize_email(self.email)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip() or self.email


class Role(models.TextChoices):
    """Perfis (especificação §8). O Super Administrador é `User.is_platform_admin`."""

    OWNER = "OWNER", "Proprietário"
    ADMIN = "ADMIN", "Administrador"
    MANAGER = "MANAGER", "Gerente"
    RECEPTIONIST = "RECEPTIONIST", "Recepcionista"
    WORKSHOP_CHIEF = "WORKSHOP_CHIEF", "Chefe de oficina"
    MECHANIC = "MECHANIC", "Mecânico"
    FINANCE = "FINANCE", "Financeiro"
    CUSTOMER = "CUSTOMER", "Cliente"


STAFF_ROLES = frozenset(role for role in Role if role != Role.CUSTOMER)

# Escolhas de perfil atribuíveis à equipa (convites e gestão de membros).
STAFF_ROLE_CHOICES = [choice for choice in Role.choices if choice[0] != Role.CUSTOMER]

# Perfis que, por natureza, abrangem todas as oficinas da empresa.
COMPANY_WIDE_ROLES = frozenset({Role.OWNER, Role.ADMIN})


class Membership(TenantOwnedModel):
    """Vínculo entre um utilizador e uma empresa, com um perfil.

    Regras v1 (ADR-0005):
    - no máximo uma membership por (empresa, utilizador);
    - no máximo UMA membership de equipa (perfil ≠ CUSTOMER) activa por utilizador;
    - várias memberships CUSTOMER são permitidas (uma por empresa).
    O acesso a oficinas específicas é definido na app `workshops` (Tarefa 2.3).
    """

    user = models.ForeignKey(
        User, on_delete=models.PROTECT, related_name="memberships", verbose_name="utilizador"
    )
    role = models.CharField("perfil", max_length=20, choices=Role.choices)
    all_workshops = models.BooleanField(
        "acesso a todas as oficinas",
        default=False,
        help_text="Se desmarcado, o acesso limita-se às oficinas atribuídas.",
    )
    is_active = models.BooleanField("activa", default=True)

    class Meta:
        verbose_name = "vínculo a empresa"
        verbose_name_plural = "vínculos a empresas"
        ordering = ["tenant", "user"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "user"], name="accounts_membership_tenant_user_unique"
            ),
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(is_active=True) & ~models.Q(role=Role.CUSTOMER),
                name="accounts_membership_one_active_staff",
            ),
        ]
        indexes = [models.Index(fields=["tenant", "role"], name="accounts_mem_tenant_role_idx")]

    def __str__(self) -> str:
        return f"{self.user} — {self.get_role_display()} em {self.tenant}"

    @property
    def is_staff_role(self) -> bool:
        return self.role in STAFF_ROLES


# Hierarquia de perfis: só se atribuem perfis de nível inferior ao próprio
# (excepto o Proprietário, que pode nomear outros Proprietários) — 06_SECURITY.md §5.
ROLE_LEVEL: dict[str, int] = {
    Role.OWNER: 100,
    Role.ADMIN: 90,
    Role.MANAGER: 70,
    Role.WORKSHOP_CHIEF: 60,
    Role.FINANCE: 50,
    Role.RECEPTIONIST: 50,
    Role.MECHANIC: 40,
    Role.CUSTOMER: 10,
}


class Invitation(TenantOwnedModel):
    """Convite para a equipa de uma empresa (RF-ACC-05).

    O token só existe em claro no e-mail enviado; aqui guarda-se o SHA-256.
    """

    email = models.EmailField("e-mail")
    role = models.CharField("perfil", max_length=20, choices=Role.choices)
    all_workshops = models.BooleanField("acesso a todas as oficinas", default=False)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    expires_at = models.DateTimeField("expira em")
    invited_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="+", verbose_name="convidado por"
    )
    accepted_at = models.DateTimeField("aceite em", null=True, blank=True)
    accepted_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    revoked_at = models.DateTimeField("revogado em", null=True, blank=True)

    class Meta:
        verbose_name = "convite"
        verbose_name_plural = "convites"
        ordering = ["-created_at"]
        constraints = [
            # No máximo um convite pendente por e-mail em cada empresa.
            models.UniqueConstraint(
                fields=["tenant", "email"],
                condition=models.Q(accepted_at__isnull=True, revoked_at__isnull=True),
                name="accounts_invitation_one_pending",
            ),
        ]

    def __str__(self) -> str:
        return f"Convite {self.email} ({self.get_role_display()})"

    @property
    def status(self) -> str:
        from django.utils import timezone

        if self.accepted_at:
            return "ACEITE"
        if self.revoked_at:
            return "REVOGADO"
        if self.expires_at <= timezone.now():
            return "EXPIRADO"
        return "PENDENTE"
