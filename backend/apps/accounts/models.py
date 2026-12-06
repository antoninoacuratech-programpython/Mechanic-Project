"""Utilizadores e perfis da oficina."""

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower

from apps.core.models import TimeStampedModel, UUIDModel


def normalize_email(email: str) -> str:
    """E-mail sem espaços e em minúsculas: o login não distingue maiúsculas."""
    return (email or "").strip().lower()


class Role(models.TextChoices):
    """Perfis da oficina."""

    ADMIN = "ADMIN", "Administrador"
    MANAGER = "MANAGER", "Gerente"
    RECEPTIONIST = "RECEPTIONIST", "Recepcionista"
    WORKSHOP_CHIEF = "WORKSHOP_CHIEF", "Chefe de oficina"
    MECHANIC = "MECHANIC", "Mecânico"
    WAREHOUSE = "WAREHOUSE", "Armazém"
    CASHIER = "CASHIER", "Caixa"


# Perfis que executam trabalho técnico e podem ter ficha de mecânico.
TECHNICAL_ROLES = frozenset({Role.MECHANIC, Role.WORKSHOP_CHIEF})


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
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str | None = None, **extra_fields) -> "User":
        """Administrador da oficina com acesso ao admin do Django."""
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["role"] = Role.ADMIN
        return self._create_user(email, password, **extra_fields)

    def get_by_natural_key(self, username: str) -> "User":
        return self.get(email=normalize_email(username))


class User(UUIDModel, TimeStampedModel, AbstractBaseUser, PermissionsMixin):
    email = models.EmailField("e-mail", unique=True)
    first_name = models.CharField("nome", max_length=150, blank=True)
    last_name = models.CharField("apelido", max_length=150, blank=True)
    phone = models.CharField("telefone", max_length=20, blank=True)
    # Desconto máximo (% do valor bruto do orçamento) que o utilizador aplica sem
    # aprovação. Quem aprova descontos não tem limite.
    discount_limit = models.DecimalField(
        "limite de desconto (%)",
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    is_active = models.BooleanField("activo", default=True)
    is_staff = models.BooleanField("acesso ao admin Django", default=False)
    role = models.CharField(
        "perfil", max_length=20, choices=Role.choices, default=Role.RECEPTIONIST
    )
    # Incrementado ao desactivar o utilizador ou alterar a palavra-passe:
    # invalida todos os tokens emitidos antes.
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
