"""Empresas assinantes e base de isolamento multi-tenant (ADR-0003)."""

from zoneinfo import available_timezones

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import BaseModel


class TenantStatus(models.TextChoices):
    EM_TESTE = "EM_TESTE", "Em teste"
    ACTIVA = "ACTIVA", "Activa"
    SUSPENSA = "SUSPENSA", "Suspensa"
    CANCELADA = "CANCELADA", "Cancelada"


# Estados em que a empresa pode usar o sistema (RF-TEN-03).
OPERATIONAL_STATUSES = frozenset({TenantStatus.EM_TESTE, TenantStatus.ACTIVA})


class Tenant(BaseModel):
    legal_name = models.CharField("razão social", max_length=200)
    trade_name = models.CharField("nome comercial", max_length=200)
    nif = models.CharField("NIF", max_length=20, unique=True)
    slug = models.SlugField("identificador", max_length=60, unique=True)
    status = models.CharField(
        "estado", max_length=20, choices=TenantStatus.choices, default=TenantStatus.EM_TESTE
    )
    email = models.EmailField("e-mail", blank=True)
    phone = models.CharField("telefone", max_length=20, blank=True)

    class Meta:
        verbose_name = "empresa"
        verbose_name_plural = "empresas"
        ordering = ["trade_name"]

    def __str__(self) -> str:
        return self.trade_name

    @property
    def is_operational(self) -> bool:
        return self.status in OPERATIONAL_STATUSES


def validate_timezone(value: str) -> None:
    if value not in available_timezones():
        raise ValidationError("Fuso horário inválido: %(value)s", params={"value": value})


class TenantSettings(models.Model):
    """Configurações da empresa. Criadas automaticamente com a empresa."""

    tenant = models.OneToOneField(
        Tenant, primary_key=True, on_delete=models.CASCADE, related_name="settings"
    )
    currency = models.CharField("moeda (ISO 4217)", max_length=3, default="AOA")
    timezone = models.CharField(
        "fuso horário", max_length=64, default="Africa/Luanda", validators=[validate_timezone]
    )
    locale = models.CharField("localização", max_length=10, default="pt-AO")
    # ADR-0008: a taxa de IVA nunca é fixada no código. Vazia até ser configurada;
    # a emissão de orçamentos (Fase 3) exige que esteja definida.
    default_vat_rate = models.DecimalField(
        "taxa de IVA por omissão (%)",
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    allow_negative_stock = models.BooleanField("permitir stock negativo", default=False)
    quote_validity_days = models.PositiveSmallIntegerField(
        "validade dos orçamentos (dias)", default=15, validators=[MinValueValidator(1)]
    )
    updated_at = models.DateTimeField("actualizado em", auto_now=True)

    class Meta:
        verbose_name = "configurações da empresa"
        verbose_name_plural = "configurações das empresas"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(default_vat_rate__gte=0, default_vat_rate__lte=100)
                | models.Q(default_vat_rate__isnull=True),
                name="tenants_settings_vat_rate_range",
            ),
        ]

    def __str__(self) -> str:
        return f"Configurações de {self.tenant}"


class TenantOwnedModel(BaseModel):
    """Base de todas as entidades operacionais: pertencem a uma empresa.

    `tenant` não é editável: é atribuído pelo servidor a partir do contexto
    do pedido e nunca aceite do cliente (06_SECURITY.md, T4).
    """

    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name="+",
        editable=False,
        verbose_name="empresa",
    )

    class Meta:
        abstract = True
