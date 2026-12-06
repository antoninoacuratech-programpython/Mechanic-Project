"""Documentos de cobrança (internos, não fiscais), pagamentos e recibos.

A factura fiscal é emitida no software certificado da oficina; aqui fica o
número dela. Os documentos guardam um retrato (snapshot) do emitente, do
cliente e das linhas, e nunca se apagam: anulam-se (documento) ou estornam-se
(pagamento), com motivo.
"""

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import BaseModel
from apps.customers.models import Customer
from apps.service_orders.models import ServiceOrder


def _money(label: str, **kwargs) -> models.DecimalField:
    return models.DecimalField(label, max_digits=16, decimal_places=2, **kwargs)


class InvoiceStatus(models.TextChoices):
    EMITIDA = "EMITIDA", "Por pagar"
    PARCIAL = "PARCIAL", "Paga em parte"
    PAGA = "PAGA", "Paga"
    ANULADA = "ANULADA", "Anulada"


OPEN_INVOICE = (InvoiceStatus.EMITIDA, InvoiceStatus.PARCIAL)


class Invoice(BaseModel):
    """Documento de cobrança de uma OS (uma em vigor por OS)."""

    number = models.CharField("número", max_length=20)
    service_order = models.ForeignKey(
        ServiceOrder, on_delete=models.PROTECT, related_name="invoices", verbose_name="OS"
    )
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name="invoices", verbose_name="cliente"
    )
    status = models.CharField(
        "estado", max_length=10, choices=InvoiceStatus.choices, default=InvoiceStatus.EMITIDA
    )
    # Retrato no momento da emissão.
    issuer_name = models.CharField("emitente", max_length=200)
    issuer_nif = models.CharField("NIF do emitente", max_length=20, blank=True)
    issuer_address = models.CharField("morada do emitente", max_length=255, blank=True)
    customer_name = models.CharField("nome do cliente", max_length=200)
    customer_nif = models.CharField("NIF do cliente", max_length=20, blank=True)
    customer_address = models.CharField("morada do cliente", max_length=255, blank=True)
    vehicle_plate = models.CharField("matrícula", max_length=20, blank=True)
    vehicle_description = models.CharField("veículo", max_length=200, blank=True)
    subtotal = _money("subtotal", default=0)
    discount_total = _money("descontos", default=0)
    tax_total = _money("imposto", default=0)
    total = _money("total", default=0)
    paid_amount = _money("pago", default=0)
    due_date = models.DateField("vencimento", null=True, blank=True)
    notes = models.TextField("notas", blank=True)
    # Número da factura emitida no software certificado (AGT).
    fiscal_number = models.CharField("n.º da factura fiscal", max_length=60, blank=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Entrega do veículo antes de pago na totalidade, autorizada pela Direcção.
    credit_reason = models.CharField("motivo do crédito", max_length=255, blank=True)
    credit_authorized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    credit_authorized_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField("motivo da anulação", max_length=255, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    # Rectificação: o documento que este substitui (anulado).
    replaces = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="replaced_by",
        verbose_name="substitui",
    )

    class Meta:
        verbose_name = "documento de cobrança"
        verbose_name_plural = "documentos de cobrança"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"])]
        constraints = [
            models.UniqueConstraint(fields=["number"], name="bill_invoice_unique_number"),
            models.UniqueConstraint(
                fields=["service_order"],
                condition=~Q(status="ANULADA"),
                name="bill_invoice_one_active_per_order",
            ),
        ]

    def __str__(self) -> str:
        return self.number

    @property
    def balance(self):
        return self.total - self.paid_amount


class InvoiceLine(BaseModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    item_type = models.CharField("tipo", max_length=10)
    description = models.CharField("descrição", max_length=200)
    quantity = models.DecimalField("quantidade", max_digits=10, decimal_places=2)
    unit_price = _money("preço unitário")
    discount = _money("desconto", default=0)
    tax_rate = models.DecimalField("taxa de imposto (%)", max_digits=5, decimal_places=2)
    line_subtotal = _money("base")
    line_tax = _money("imposto")
    line_total = _money("total")
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "linha do documento"
        verbose_name_plural = "linhas do documento"
        ordering = ["position"]


class PaymentMethod(models.TextChoices):
    NUMERARIO = "NUMERARIO", "Numerário"
    MULTICAIXA = "MULTICAIXA", "Multicaixa (TPA)"
    TRANSFERENCIA = "TRANSFERENCIA", "Transferência bancária"
    OUTRO = "OUTRO", "Outro"


class Payment(BaseModel):
    """Pagamento recebido; cada um tem o seu recibo. Estorna-se, nunca se apaga."""

    number = models.CharField("n.º do recibo", max_length=20)
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    amount = _money("valor", validators=[MinValueValidator(0)])
    method = models.CharField("meio", max_length=14, choices=PaymentMethod.choices)
    reference = models.CharField("referência", max_length=100, blank=True)
    notes = models.CharField("notas", max_length=255, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    received_at = models.DateTimeField("recebido em")
    reversed_at = models.DateTimeField("estornado em", null=True, blank=True)
    reversed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reversal_reason = models.CharField("motivo do estorno", max_length=255, blank=True)

    class Meta:
        verbose_name = "pagamento"
        verbose_name_plural = "pagamentos"
        ordering = ["-received_at"]
        indexes = [models.Index(fields=["received_at"])]
        constraints = [
            models.UniqueConstraint(fields=["number"], name="bill_payment_unique_number"),
        ]

    def __str__(self) -> str:
        return self.number
