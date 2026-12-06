"""Fornecedores, pedidos de compra e recepção de mercadoria."""

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import BaseModel
from apps.inventory.models import Part


class Supplier(BaseModel):
    name = models.CharField("nome", max_length=150)
    nif = models.CharField("NIF", max_length=20, blank=True)
    phone = models.CharField("telefone", max_length=20, blank=True)
    email = models.EmailField("e-mail", blank=True)
    contact_name = models.CharField("pessoa de contacto", max_length=120, blank=True)
    address = models.CharField("morada", max_length=255, blank=True)
    notes = models.TextField("notas", blank=True)
    is_active = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "fornecedor"
        verbose_name_plural = "fornecedores"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["nif"], condition=~Q(nif=""), name="pur_supplier_unique_nif"
            ),
        ]

    def __str__(self) -> str:
        return self.name


class PurchaseStatus(models.TextChoices):
    RASCUNHO = "RASCUNHO", "Rascunho"
    PENDENTE = "PENDENTE", "Aguarda aprovação"
    APROVADO = "APROVADO", "Aprovado"
    PARCIAL = "PARCIAL", "Recebido em parte"
    RECEBIDO = "RECEBIDO", "Recebido"
    REJEITADO = "REJEITADO", "Rejeitado"
    CANCELADO = "CANCELADO", "Cancelado"


class PurchaseOrder(BaseModel):
    """Pedido de compra: o Armazém pede, a Direcção aprova (quem pede não aprova)."""

    number = models.CharField("número", max_length=20)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchase_orders")
    status = models.CharField(
        "estado", max_length=10, choices=PurchaseStatus.choices, default=PurchaseStatus.RASCUNHO
    )
    expected_date = models.DateField("entrega prevista", null=True, blank=True)
    notes = models.TextField("notas", blank=True)
    total = models.DecimalField("total estimado", max_digits=16, decimal_places=2, default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField("nota da decisão", max_length=255, blank=True)

    class Meta:
        verbose_name = "pedido de compra"
        verbose_name_plural = "pedidos de compra"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"])]
        constraints = [
            models.UniqueConstraint(fields=["number"], name="pur_order_unique_number"),
        ]

    def __str__(self) -> str:
        return self.number


class PurchaseOrderItem(BaseModel):
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="items"
    )
    part = models.ForeignKey(Part, on_delete=models.PROTECT, related_name="+")
    quantity = models.DecimalField(
        "quantidade", max_digits=12, decimal_places=3, validators=[MinValueValidator(0)]
    )
    unit_cost = models.DecimalField(
        "custo unitário",
        max_digits=16,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    received_quantity = models.DecimalField(
        "quantidade recebida", max_digits=12, decimal_places=3, default=0
    )

    class Meta:
        verbose_name = "linha do pedido de compra"
        verbose_name_plural = "linhas do pedido de compra"
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="pur_item_qty_gt_0"),
        ]


class GoodsReceipt(BaseModel):
    """Recepção de mercadoria (total ou parcial) de um pedido aprovado."""

    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="receipts"
    )
    supplier_document = models.CharField("guia / factura do fornecedor", max_length=60, blank=True)
    notes = models.CharField("notas", max_length=255, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "recepção de mercadoria"
        verbose_name_plural = "recepções de mercadoria"
        ordering = ["-created_at"]


class GoodsReceiptItem(BaseModel):
    receipt = models.ForeignKey(GoodsReceipt, on_delete=models.CASCADE, related_name="items")
    order_item = models.ForeignKey(
        PurchaseOrderItem, on_delete=models.PROTECT, related_name="receipt_items"
    )
    quantity = models.DecimalField("quantidade", max_digits=12, decimal_places=3)
    unit_cost = models.DecimalField("custo unitário", max_digits=16, decimal_places=2)

    class Meta:
        verbose_name = "linha da recepção"
        verbose_name_plural = "linhas da recepção"
