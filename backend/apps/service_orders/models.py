"""Orçamentos e ordens de serviço.

Valores em Decimal com 2 casas; cada linha guarda um *snapshot* de
descrição, preço e taxa: alterar o catálogo não muda documentos existentes.
Documentos internos, não fiscais.
"""

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import BaseModel
from apps.customers.models import Customer
from apps.diagnostics.models import Diagnostic
from apps.mechanics.models import Mechanic
from apps.vehicles.models import Vehicle


def _money(label: str, **kwargs) -> models.DecimalField:
    return models.DecimalField(label, max_digits=16, decimal_places=2, **kwargs)


# --- Catálogo -------------------------------------------------------------


class ServiceCategory(BaseModel):
    name = models.CharField("nome", max_length=80)

    class Meta:
        verbose_name = "categoria de serviço"
        verbose_name_plural = "categorias de serviço"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["name"], name="so_category_unique_name"),
        ]

    def __str__(self) -> str:
        return self.name


class ServiceCatalogItem(BaseModel):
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
                fields=["code"], condition=~Q(code=""), name="so_catalog_unique_code"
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


class LineFields(BaseModel):
    """Campos de uma linha com snapshot de preço e taxa."""

    item_type = models.CharField("tipo", max_length=10, choices=ItemType.choices)
    service_item = models.ForeignKey(
        ServiceCatalogItem, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # Peça do inventário (linhas do tipo PART). Opcional: peças avulsas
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


# --- Ordem de serviço --------------------------------------------------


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


class FuelLevel(models.TextChoices):
    RESERVA = "RESERVA", "Reserva"
    QUARTER = "QUARTER", "1/4"
    HALF = "HALF", "1/2"
    THREE_QUARTERS = "THREE_QUARTERS", "3/4"
    FULL = "FULL", "Cheio"


class ServiceOrder(Totals, BaseModel):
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
    # Recepção do veículo: editável até ser validada; depois fica como registo.
    customer_complaint = models.TextField("reclamação do cliente", blank=True)
    fuel_level = models.CharField(
        "nível de combustível", max_length=16, choices=FuelLevel.choices, blank=True
    )
    condition_notes = models.TextField("estado do veículo", blank=True)
    belongings = models.TextField("objectos deixados no veículo", blank=True)
    reception_validated_at = models.DateTimeField("recepção validada em", null=True, blank=True)
    reception_validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="recepção validada por",
    )
    cancel_reason = models.CharField("motivo do cancelamento", max_length=200, blank=True)
    # Início dos trabalhos sem orçamento aprovado, autorizado pela Direcção.
    exceptional_start_reason = models.CharField(
        "motivo do início excepcional", max_length=255, blank=True
    )
    exceptional_start_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    exceptional_start_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "ordem de serviço"
        verbose_name_plural = "ordens de serviço"
        ordering = ["-created_at"]
        indexes = [
            # Listas por estado ordenadas por data (o prefixo `status` cobre filtros só por estado).
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["vehicle", "-created_at"]),
            # Painel: entregues / concluídas no dia e no mês.
            models.Index(fields=["delivered_at"]),
            models.Index(fields=["completed_at"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["number"], name="so_order_unique_number"),
        ]

    def __str__(self) -> str:
        return self.number


class ReceptionPhoto(BaseModel):
    """Fotografia do estado do veículo à entrada."""

    service_order = models.ForeignKey(
        ServiceOrder, on_delete=models.CASCADE, related_name="reception_photos"
    )
    file = models.OneToOneField(
        "files.StoredFile", on_delete=models.PROTECT, related_name="reception_photo"
    )
    caption = models.CharField("legenda", max_length=200, blank=True)

    class Meta:
        verbose_name = "fotografia da recepção"
        verbose_name_plural = "fotografias da recepção"
        ordering = ["created_at"]


class ServiceOrderItem(LineFields):
    """Linha aprovada da OS — copiada de um orçamento aprovado (snapshot)."""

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


class ServiceOrderTask(BaseModel):
    """Tarefa da OS atribuída a um mecânico."""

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


class ServiceOrderStatusHistory(BaseModel):
    """Histórico de estados: quem, quando, de/para, motivo. Só inserção."""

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


# --- Orçamento ---------------------------------------------------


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


class DiscountApproval(models.TextChoices):
    PENDENTE = "PENDENTE", "Pendente"
    APROVADO = "APROVADO", "Aprovado"
    REJEITADO = "REJEITADO", "Rejeitado"


class Quote(Totals, BaseModel):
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
    # Orçamento de uma OS existente (inicial ou trabalho adicional).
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
    # Comprovativo da decisão do cliente (fotografia ou PDF); não se substitui.
    decision_proof = models.OneToOneField(
        "files.StoredFile",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="quote_decision",
    )
    # Pedido de aprovação de desconto acima do limite de quem envia o orçamento.
    discount_approval = models.CharField(
        "aprovação do desconto", max_length=10, choices=DiscountApproval.choices, blank=True
    )
    discount_requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    discount_requested_at = models.DateTimeField(null=True, blank=True)
    discount_request_note = models.CharField(max_length=255, blank=True)
    discount_decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    discount_decided_at = models.DateTimeField(null=True, blank=True)
    discount_decision_note = models.CharField(max_length=255, blank=True)
    # Percentagem aprovada: um desconto maior volta a exigir aprovação.
    discount_approved_percent = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "orçamento"
        verbose_name_plural = "orçamentos"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["decided_at"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["number"], name="so_quote_unique_number"),
        ]

    def __str__(self) -> str:
        return f"{self.number} (rev. {self.revision})"


class QuoteItem(LineFields):
    quote = models.ForeignKey(Quote, on_delete=models.CASCADE, related_name="items")

    class Meta(LineFields.Meta):
        verbose_name = "linha do orçamento"
        verbose_name_plural = "linhas do orçamento"


class PartRequestStatus(models.TextChoices):
    PENDENTE = "PENDENTE", "Aguarda validação"
    VALIDADO = "VALIDADO", "Aguarda armazém"
    RESERVADO = "RESERVADO", "Reservado"
    SEM_STOCK = "SEM_STOCK", "Sem stock (aguarda compra)"
    ENTREGUE = "ENTREGUE", "Entregue"
    REJEITADO = "REJEITADO", "Rejeitado"
    CANCELADO = "CANCELADO", "Cancelado"


# Pedidos que ainda contam para a quantidade aprovada da linha.
OPEN_PART_REQUEST = (
    PartRequestStatus.PENDENTE,
    PartRequestStatus.VALIDADO,
    PartRequestStatus.RESERVADO,
    PartRequestStatus.SEM_STOCK,
)


class PartRequest(BaseModel):
    """Pedido de peças de uma linha aprovada da OS.

    Mecânico pede → Chefe valida → Armazém reserva (ou regista falta de stock) →
    Armazém entrega (saída de stock da linha).
    """

    service_order = models.ForeignKey(
        ServiceOrder, on_delete=models.CASCADE, related_name="part_requests"
    )
    item = models.ForeignKey(
        ServiceOrderItem, on_delete=models.PROTECT, related_name="part_requests"
    )
    task = models.ForeignKey(
        ServiceOrderTask, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Linha do pedido de compra que vai repor a falta de stock.
    purchase_item = models.ForeignKey(
        "purchasing.PurchaseOrderItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="part_requests",
    )
    quantity = models.DecimalField(
        "quantidade", max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )
    status = models.CharField(
        "estado",
        max_length=10,
        choices=PartRequestStatus.choices,
        default=PartRequestStatus.PENDENTE,
    )
    note = models.CharField("observação", max_length=255, blank=True)
    # Motivo da rejeição, do cancelamento ou da falta de stock.
    status_note = models.CharField("nota do estado", max_length=255, blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    validated_at = models.DateTimeField(null=True, blank=True)
    reserved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reserved_at = models.DateTimeField(null=True, blank=True)
    delivered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    delivered_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "pedido de peças"
        verbose_name_plural = "pedidos de peças"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"])]
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="so_part_request_qty_pos"),
        ]

    def __str__(self) -> str:
        return f"{self.item.description} × {self.quantity}"


class QualityResult(models.TextChoices):
    APROVADO = "APROVADO", "Aprovado"
    REPROVADO = "REPROVADO", "Reprovado"


class QualityCheck(BaseModel):
    """Inspecção de controlo de qualidade. Cada inspecção fica registada (histórico)."""

    service_order = models.ForeignKey(
        ServiceOrder, on_delete=models.CASCADE, related_name="quality_checks"
    )
    result = models.CharField("resultado", max_length=10, choices=QualityResult.choices)
    # [{"label": str, "ok": bool, "note": str}], pela ordem da checklist.
    items = models.JSONField("checklist", default=list)
    road_test = models.BooleanField("teste de estrada feito", default=False)
    notes = models.TextField("observações", blank=True)
    inspector = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "controlo de qualidade"
        verbose_name_plural = "controlos de qualidade"
        ordering = ["created_at"]
