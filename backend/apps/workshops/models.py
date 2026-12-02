"""Oficinas/filiais (RF-WSH-01..04)."""

from django.core.validators import RegexValidator
from django.db import models

from apps.accounts.models import Membership
from apps.tenants.models import TenantOwnedModel

workshop_code_validator = RegexValidator(
    r"^[A-Z0-9]{2,10}$",
    "Use 2 a 10 letras maiúsculas ou algarismos, sem espaços (ex.: LDA, VIANA2).",
)


class Workshop(TenantOwnedModel):
    name = models.CharField("nome", max_length=150)
    # Prefixo dos números de documentos (ADR-0009), ex.: LDA-2026-000123.
    code = models.CharField("código", max_length=10, validators=[workshop_code_validator])
    address = models.CharField("morada", max_length=255, blank=True)
    province = models.CharField("província", max_length=60, blank=True)
    municipality = models.CharField("município", max_length=60, blank=True)
    phone = models.CharField("telefone", max_length=20, blank=True)
    email = models.EmailField("e-mail", blank=True)
    is_headquarters = models.BooleanField("sede", default=False)
    is_active = models.BooleanField("activa", default=True)

    class Meta:
        verbose_name = "oficina"
        verbose_name_plural = "oficinas"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "code"], name="workshops_tenant_code_unique"),
            models.UniqueConstraint(
                fields=["tenant"],
                condition=models.Q(is_headquarters=True),
                name="workshops_one_headquarters_per_tenant",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class WorkshopAccess(TenantOwnedModel):
    """Oficinas a que uma membership tem acesso quando `all_workshops` é falso.

    Fica nesta app (e não em `accounts`) para respeitar a matriz de
    dependências: `workshops` depende de `accounts`, não o inverso.
    """

    membership = models.ForeignKey(
        Membership, on_delete=models.CASCADE, related_name="workshop_accesses"
    )
    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE, related_name="accesses")

    class Meta:
        verbose_name = "acesso a oficina"
        verbose_name_plural = "acessos a oficinas"
        constraints = [
            models.UniqueConstraint(
                fields=["membership", "workshop"], name="workshops_access_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.membership.user} → {self.workshop}"


class DocumentSequence(TenantOwnedModel):
    """Contador de numeração por oficina, tipo de documento e ano (ADR-0009).

    Incrementado com `SELECT … FOR UPDATE`: sem saltos nem duplicados sob
    concorrência. Vive em `workshops` para servir OS, orçamentos e, mais tarde,
    recibos (camadas acima).
    """

    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name="sequences")
    doc_type = models.CharField("tipo de documento", max_length=10)
    year = models.PositiveSmallIntegerField("ano")
    last_value = models.PositiveIntegerField("último número", default=0)

    class Meta:
        verbose_name = "sequência de documentos"
        verbose_name_plural = "sequências de documentos"
        constraints = [
            models.UniqueConstraint(
                fields=["workshop", "doc_type", "year"], name="workshops_sequence_unique"
            ),
        ]
