"""Modelos abstractos comuns (04_DATABASE_DESIGN.md §1).

`core` não depende de nenhum módulo de domínio. O sistema gere uma única
oficina (ADR-0019): os dados e as configurações dessa oficina vivem no
singleton `Oficina`.
"""

import uuid
from zoneinfo import available_timezones

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class UUIDModel(models.Model):
    """Chave primária UUID v4, também usada como identificador público (ADR-0004)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(models.Model):
    """Datas de criação e actualização, sempre em UTC (RNF-24)."""

    created_at = models.DateTimeField("criado em", auto_now_add=True)
    updated_at = models.DateTimeField("actualizado em", auto_now=True)

    class Meta:
        abstract = True


class BaseModel(UUIDModel, TimeStampedModel):
    """Base de todas as entidades do sistema."""

    class Meta:
        abstract = True


class AuditLog(UUIDModel):
    """Registo de auditoria de operações críticas (RF-AUD-01..03, ADR-0013).

    Apenas inserção: a aplicação não edita nem apaga registos. `actor_id` é um
    UUID sem chave estrangeira — `core` não depende de outras apps e o registo
    sobrevive à eventual remoção das entidades referidas.
    """

    created_at = models.DateTimeField("data/hora", auto_now_add=True, db_index=True)
    actor_id = models.UUIDField("autor", null=True, blank=True)
    actor_email = models.EmailField("e-mail do autor", blank=True)
    action = models.CharField("acção", max_length=80, db_index=True)
    entity_type = models.CharField("tipo de entidade", max_length=80, blank=True)
    entity_id = models.CharField("identificador da entidade", max_length=64, blank=True)
    changes = models.JSONField("alterações", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    user_agent = models.CharField("navegador/aplicação", max_length=255, blank=True)
    request_id = models.CharField("identificador do pedido", max_length=64, blank=True)

    class Meta:
        verbose_name = "registo de auditoria"
        verbose_name_plural = "registos de auditoria"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["entity_type", "entity_id"], name="core_audit_entity_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} ({self.actor_email or '-'})"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Registos de auditoria não podem ser alterados.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Registos de auditoria não podem ser apagados.")


def validate_timezone(value: str) -> None:
    if value not in available_timezones():
        raise ValidationError("Fuso horário inválido: %(value)s", params={"value": value})


class Oficina(models.Model):
    """Dados e configurações da oficina (singleton: uma única linha, pk=1).

    Use sempre `Oficina.get()`: cria a linha com valores por omissão se ainda
    não existir.
    """

    SINGLETON_PK = 1

    id = models.PositiveSmallIntegerField(primary_key=True, default=SINGLETON_PK, editable=False)
    name = models.CharField("nome", max_length=200, default="Minha Oficina")
    legal_name = models.CharField("razão social", max_length=200, blank=True)
    nif = models.CharField("NIF", max_length=20, blank=True)
    email = models.EmailField("e-mail", blank=True)
    phone = models.CharField("telefone", max_length=20, blank=True)
    address = models.CharField("morada", max_length=255, blank=True)
    city = models.CharField("cidade", max_length=100, blank=True)
    province = models.CharField("província", max_length=100, blank=True)
    currency = models.CharField("moeda (ISO 4217)", max_length=3, default="AOA")
    timezone = models.CharField(
        "fuso horário", max_length=64, default="Africa/Luanda", validators=[validate_timezone]
    )
    # ADR-0008: a taxa de IVA nunca é fixada no código. Vazia até ser configurada;
    # a emissão de orçamentos exige que esteja definida.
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
        verbose_name = "oficina"
        verbose_name_plural = "oficina"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="core_oficina_singleton"),
            models.CheckConstraint(
                condition=models.Q(default_vat_rate__gte=0, default_vat_rate__lte=100)
                | models.Q(default_vat_rate__isnull=True),
                name="core_oficina_vat_rate_range",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        self.pk = self.SINGLETON_PK
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("A oficina não pode ser apagada.")

    @classmethod
    def get(cls) -> "Oficina":
        oficina, _ = cls.objects.get_or_create(pk=cls.SINGLETON_PK)
        return oficina


class DocumentSequence(BaseModel):
    """Contador anual de números de documento (ADR-0009): OS, orçamentos…"""

    doc_type = models.CharField("tipo de documento", max_length=20)
    year = models.PositiveSmallIntegerField("ano")
    last_value = models.PositiveIntegerField("último número", default=0)

    class Meta:
        verbose_name = "sequência de documentos"
        verbose_name_plural = "sequências de documentos"
        constraints = [
            models.UniqueConstraint(
                fields=["doc_type", "year"], name="core_docseq_unique_type_year"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.doc_type} {self.year}: {self.last_value}"
