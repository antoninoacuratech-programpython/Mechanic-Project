"""Planos e assinaturas SaaS (RF-SUB-01..03)."""

from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import BaseModel
from apps.tenants.models import Tenant


class LimitKey(models.TextChoices):
    """Recursos limitados por plano. O valor é o nome do campo em Plan."""

    WORKSHOPS = "max_workshops", "oficinas"
    USERS = "max_users", "utilizadores da equipa"
    ORDERS_MONTH = "max_orders_month", "ordens de serviço por mês"
    STORAGE_MB = "max_storage_mb", "armazenamento (MB)"


def _limit_field(label: str) -> models.PositiveIntegerField:
    return models.PositiveIntegerField(label, null=True, blank=True, help_text="Vazio = ilimitado.")


class Plan(BaseModel):
    code = models.SlugField("código", max_length=40, unique=True)
    name = models.CharField("nome", max_length=100)
    monthly_price = models.DecimalField(
        "preço mensal (Kz)", max_digits=16, decimal_places=2, validators=[MinValueValidator(0)]
    )
    trial_days = models.PositiveSmallIntegerField("dias de teste", default=14)
    max_workshops = _limit_field("máximo de oficinas")
    max_users = _limit_field("máximo de utilizadores da equipa")
    max_orders_month = _limit_field("máximo de OS por mês")
    max_storage_mb = _limit_field("armazenamento máximo (MB)")
    is_active = models.BooleanField(
        "disponível", default=True, help_text="Planos inactivos não aceitam novas assinaturas."
    )

    class Meta:
        verbose_name = "plano"
        verbose_name_plural = "planos"
        ordering = ["monthly_price", "name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(monthly_price__gte=0), name="subscriptions_plan_price_gte_0"
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def limit(self, key: str) -> int | None:
        return getattr(self, LimitKey(key).value)


class SubscriptionStatus(models.TextChoices):
    TRIAL = "TRIAL", "Em teste"
    ACTIVE = "ACTIVE", "Activa"
    PAST_DUE = "PAST_DUE", "Pagamento em atraso"
    SUSPENDED = "SUSPENDED", "Suspensa"
    CANCELLED = "CANCELLED", "Cancelada"


class Subscription(BaseModel):
    """Assinatura da empresa: exactamente uma por empresa (RF-SUB-02)."""

    tenant = models.OneToOneField(
        Tenant, on_delete=models.PROTECT, related_name="subscription", verbose_name="empresa"
    )
    plan = models.ForeignKey(
        Plan, on_delete=models.PROTECT, related_name="subscriptions", verbose_name="plano"
    )
    status = models.CharField(
        "estado",
        max_length=20,
        choices=SubscriptionStatus.choices,
        default=SubscriptionStatus.TRIAL,
    )
    trial_ends_at = models.DateField("fim do período de teste", null=True, blank=True)
    current_period_start = models.DateField("início do período", null=True, blank=True)
    current_period_end = models.DateField("fim do período", null=True, blank=True)
    cancelled_at = models.DateTimeField("cancelada em", null=True, blank=True)

    class Meta:
        verbose_name = "assinatura"
        verbose_name_plural = "assinaturas"

    def __str__(self) -> str:
        return f"{self.tenant} — {self.plan} ({self.get_status_display()})"
