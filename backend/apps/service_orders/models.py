"""Orçamentos e ordens de serviço (RF-SOR-01..13).

Valores em Decimal com 2 casas (ADR-0008); cada linha guarda um *snapshot* de
descrição, preço e taxa: alterar o catálogo não muda documentos existentes.
Documentos internos, não fiscais (ADR-0011).
"""

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.customers.models import Customer
from apps.diagnostics.models import Diagnostic
from apps.mechanics.models import Mechanic
from apps.tenants.models import TenantOwnedModel
from apps.vehicles.models import Vehicle
from apps.workshops.models import Workshop


def _money(label: str, **kwargs) -> models.DecimalField:
    return models.DecimalField(label, max_digits=16, decimal_places=2, **kwargs)


# --- Catálogo (RF-SOR-01) -------------------------------------------------------------


class ServiceCategory(TenantOwnedModel):
    name = models.CharField("nome", max_length=80)

    class Meta:
        verbose_name = "categoria de serviço"
        verbose_name_plural = "categorias de serviço"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "name"], name="so_category_unique_name"),
        ]

    def __str__(self) -> str:
        return self.name


class ServiceCatalogItem(TenantOwnedModel):
    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="items",
        verbose_name="categoria",
    )
    code = models.CharField("código", max_length=20, blank=True)
    name = models.CharField("nome", max_length=150)
    default_price = _money("preço (Kz)", validators=[MinValueValidator(0)])
    estimated_hours = models.DecimalField(
        "tempo estimado (h)", max_digits=6, decimal_places=2, null=True, blank=True
    )
    is_active = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "serviço do catálogo"
        verbose_name_plural = "catálogo de serviços"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "code"], condition=~Q(code=""), name="so_catalog_unique_code"
            ),
            models.CheckConstraint(
                condition=Q(default_price__gte=0), name="so_catalog_price_gte_0"
            ),
        ]

    def __str__(self) -> str:
        return self.name


# --- Linhas (comuns a orçamentos e OS) -----------------------------------------------


class ItemType(models.TextChoices):
    LABOUR = "LABOUR", "Mão-de-obra"
    PART = "PART", "Peça"
    OTHER = "OTHER", "Outro"


class LineFields(TenantOwnedModel):
    """Campos de uma linha com snapshot de preço e taxa."""

    item_type = models.CharField("tipo", max_length=10, choices=ItemType.choices)
    service_item = models.ForeignKey(
        ServiceCatalogItem, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # Peça do inventário (linhas do tipo PART; RF-SOR-10). Opcional: peças avulsas
    # sem gestão de stock continuam possíveis.
    part = models.ForeignKey(
        "inventory.Part", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    description = models.CharField("descrição", max_length=200)
    quantity = models.DecimalField(
        "quantidade", max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )
    unit_price = _money("preço unitário", validators=[MinValueValidator(0)])
    discount = _money("desconto", default=0, validators=[MinValueValidator(0)])
    tax_rate = models.DecimalField("taxa de imposto (%)", max_digits=5, decimal_places=2)
    line_subtotal = _money("base")
    line_tax = _money("imposto")
    line_total = _money("total")
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        abstract = True
        ordering = ["position"]


class Totals(models.Model):
    subtotal = _money("subtotal", default=0)
    discount_total = _money("descontos", default=0)
    tax_total = _money("imposto", default=0)
    total = _money("total", default=0)

    class Meta:
        abstract = True


# --- Ordem de serviço (RF-SOR-05..09) --------------------------------------------------


class OrderStatus(models.TextChoices):
    ABERTA = "ABERTA", "Aberta"
    EM_DIAGNOSTICO = "EM_DIAGNOSTICO", "Em diagnóstico"
    AGUARDANDO_APROVACAO = "AGUARDANDO_APROVACAO", "Aguardando aprovação"
    APROVADA = "APROVADA", "Aprovada"
    EM_EXECUCAO = "EM_EXECUCAO", "Em execução"
    AGUARDANDO_PECAS = "AGUARDANDO_PECAS", "Aguardando peças"
    CONTROLO_QUALIDADE = "CONTROLO_QUALIDADE", "Controlo de qualidade"
    CONCLUIDA = "CONCLUIDA", "Concluída"
    ENTREGUE = "ENTREGUE", "Entregue"
    CANCELADA = "CANCELADA", "Cancelada"


class Priority(models.TextChoices):
    BAIXA = "BAIXA", "Baixa"
    NORMAL = "NORMAL", "Normal"
    ALTA = "ALTA", "Alta"
    URGENTE = "URGENTE", "Urgente"


class ServiceOrder(Totals, TenantOwnedModel):
    workshop = models.ForeignKey(
        Workshop, on_delete=models.PROTECT, related_name="service_orders", verbose_name="oficina"
    )
    number = models.CharField("número", max_length=40, editable=False)
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name="service_orders", verbose_name="cliente"
    )
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.PROTECT, related_name="service_orders", verbose_name="veículo"
    )
    diagnostic = models.OneToOneField(
        Diagnostic,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="service_order",
        verbose_name="diagnóstico",
    )
    status = models.CharField(
        "estado", max_length=24, choices=OrderStatus.choices, default=OrderStatus.ABERTA
    )
    priority = models.CharField(
        "prioridade", max_length=10, choices=Priority.choices, default=Priority.NORMAL
    )
    mileage_in = models.PositiveIntegerField("quilometragem de entrada")
    mileage_out = models.PositiveIntegerField("quilometragem de saída", null=True, blank=True)
    received_at = models.DateTimeField("recebido em", auto_now_add=True)
    promised_at = models.DateTimeField("prazo prometido", null=True, blank=True)
    completed_at = models.DateTimeField("concluída em", null=True, blank=True)
    delivered_at = models.DateTimeField("entregue em", null=True, blank=True)
    responsible = models.ForeignKey(
        Mechanic,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="responsible_orders",
        verbose_name="responsável",
    )
    customer_notes = models.TextField("notas para o cliente", blank=True)
    internal_notes = models.TextField("notas internas", blank=True)
    cancel_reason = models.CharField("motivo do cancelamento", max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "ordem de serviço"
        verbose_name_plural = "ordens de serviço"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "workshop", "status"]),
            models.Index(fields=["vehicle", "-created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "number"], name="so_order_unique_number"),
        ]

    def __str__(self) -> str:
        return self.number


class ServiceOrderItem(LineFields):
    """Linha aprovada da OS — copiada de um orçamento aprovado (snapshot, RF-SOR-13)."""

    service_order = models.ForeignKey(ServiceOrder, on_delete=models.CASCADE, related_name="items")
    quote_item = models.OneToOneField(
        "QuoteItem", on_delete=models.PROTECT, null=True, blank=True, related_name="order_item"
    )
    # Quantidade já retirada do stock para esta linha (saídas − devoluções).
    issued_quantity = models.DecimalField(
        "quantidade aplicada", max_digits=10, decimal_places=2, default=0
    )

    class Meta(LineFields.Meta):
        verbose_name = "linha da OS"
        verbose_name_plural = "linhas da OS"


class TaskStatus(models.TextChoices):
    PENDENTE = "PENDENTE", "Pendente"
    EM_CURSO = "EM_CURSO", "Em curso"
    PAUSADA = "PAUSADA", "Pausada"
    CONCLUIDA = "CONCLUIDA", "Concluída"


class ServiceOrderTask(TenantOwnedModel):
    """Tarefa da OS atribuída a um mecânico (RF-SOR-09; ADR-0006)."""

    service_order = models.ForeignKey(ServiceOrder, on_delete=models.CASCADE, related_name="tasks")
    mechanic = models.ForeignKey(
        Mechanic, on_delete=models.PROTECT, related_name="tasks", verbose_name="mecânico"
    )
    service_item = models.ForeignKey(
        ServiceCatalogItem, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    title = models.CharField("tarefa", max_length=200)
    status = models.CharField(
        "estado", max_length=10, choices=TaskStatus.choices, default=TaskStatus.PENDENTE
    )
    estimated_hours = models.DecimalField(
        "horas estimadas", max_digits=6, decimal_places=2, null=True, blank=True
    )
    # Tempo acumulado das sessões terminadas; a sessão em curso começa em `running_since`.
    worked_seconds = models.PositiveIntegerField("tempo trabalhado (s)", default=0)
    running_since = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField("início", null=True, blank=True)
    finished_at = models.DateTimeField("fim", null=True, blank=True)
    notes = models.TextField("notas", blank=True)

    class Meta:
        verbose_name = "tarefa"
        verbose_name_plural = "tarefas"
        ordering = ["created_at"]
        indexes = [models.Index(fields=["mechanic", "status"])]


class ServiceOrderStatusHistory(TenantOwnedModel):
    """Histórico de estados (RF-SOR-08): quem, quando, de/para, motivo. Só inserção."""

    service_order = models.ForeignKey(
        ServiceOrder, on_delete=models.CASCADE, related_name="history"
    )
    from_status = models.CharField(max_length=24, blank=True)
    to_status = models.CharField(max_length=24)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reason = models.CharField("motivo", max_length=255, blank=True)

    class Meta:
        verbose_name = "mudança de estado"
        verbose_name_plural = "histórico de estados"
        ordering = ["created_at"]


# --- Orçamento (RF-SOR-02..04, 11) ---------------------------------------------------


class QuoteStatus(models.TextChoices):
    RASCUNHO = "RASCUNHO", "Rascunho"
    ENVIADO = "ENVIADO", "Enviado"
    APROVADO = "APROVADO", "Aprovado"
    REJEITADO = "REJEITADO", "Rejeitado"
    EXPIRADO = "EXPIRADO", "Expirado"


class DecisionChannel(models.TextChoices):
    PRESENCIAL = "PRESENCIAL", "Presencial"
    TELEFONE = "TELEFONE", "Telefone"
    EMAIL = "EMAIL", "E-mail"
    WHATSAPP = "WHATSAPP", "WhatsApp"
    PORTAL = "PORTAL", "Portal do cliente"


class Quote(Totals, TenantOwnedModel):
    workshop = models.ForeignKey(
        Workshop, on_delete=models.PROTECT, related_name="quotes", verbose_name="oficina"
    )
    number = models.CharField("número", max_length=40, editable=False)
    revision = models.PositiveSmallIntegerField("revisão", default=1)
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name="quotes", verbose_name="cliente"
    )
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.PROTECT, related_name="quotes", verbose_name="veículo"
    )
    diagnostic = models.ForeignKey(
        Diagnostic, on_delete=models.PROTECT, null=True, blank=True, related_name="quotes"
    )
    # Orçamento de uma OS existente (inicial ou trabalho adicional — RF-SOR-11).
    service_order = models.ForeignKey(
        ServiceOrder, on_delete=models.PROTECT, null=True, blank=True, related_name="quotes"
    )
    status = models.CharField(
        "estado", max_length=10, choices=QuoteStatus.choices, default=QuoteStatus.RASCUNHO
    )
    valid_until = models.DateField("válido até")
    notes = models.TextField("notas para o cliente", blank=True)
    sent_at = models.DateTimeField("enviado em", null=True, blank=True)
    decided_at = models.DateTimeField("decidido em", null=True, blank=True)
    decision_channel = models.CharField(
        "canal da decisão", max_length=12, choices=DecisionChannel.choices, blank=True
    )
    decided_by_name = models.CharField("decidido por (cliente)", max_length=150, blank=True)
    decision_recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    rejection_reason = models.CharField("motivo da rejeição", max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "orçamento"
        verbose_name_plural = "orçamentos"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["tenant", "workshop", "status"])]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "number"], name="so_quote_unique_number"),
        ]

    def __str__(self) -> str:
        return f"{self.number} (rev. {self.revision})"


class QuoteItem(LineFields):
    quote = models.ForeignKey(Quote, on_delete=models.CASCADE, related_name="items")

    class Meta(LineFields.Meta):
        verbose_name = "linha do orçamento"
        verbose_name_plural = "linhas do orçamento"
