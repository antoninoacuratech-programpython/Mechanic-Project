"""Modelos abstractos comuns (04_DATABASE_DESIGN.md §1).

`core` não depende de nenhum módulo de domínio. O modelo abstracto com
`tenant` (TenantOwnedModel) vive em `apps.tenants.models`, para respeitar a
matriz de dependências (02_FUNCTIONAL_ARCHITECTURE.md §1).
"""

import uuid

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
    """Base para entidades de plataforma (sem tenant)."""

    class Meta:
        abstract = True


class AuditLog(UUIDModel):
    """Registo de auditoria de operações críticas (RF-AUD-01..03, ADR-0013).

    Apenas inserção: a aplicação não edita nem apaga registos. `tenant_id` e
    `actor_id` são UUID sem chave estrangeira — `core` não depende de outras
    apps e o registo sobrevive à eventual remoção das entidades referidas.
    """

    created_at = models.DateTimeField("data/hora", auto_now_add=True, db_index=True)
    tenant_id = models.UUIDField("empresa", null=True, blank=True, db_index=True)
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
            models.Index(fields=["tenant_id", "-created_at"], name="core_audit_tenant_time_idx"),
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
