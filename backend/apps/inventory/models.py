"""Inventário (RF-INV-01..10; ADR-0012 — stock baseado em movimentos).

`StockMovement` é imutável e é a fonte de verdade. `StockLevel.quantity` é uma
cache actualizada na mesma transacção, sob bloqueio de linha.
"""

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.tenants.models import TenantOwnedModel
from apps.workshops.models import Workshop


def _qty(label: str, **kwargs) -> models.DecimalField:
    return models.DecimalField(label, max_digits=12, decimal_places=3, **kwargs)


def _money(label: str, **kwargs) -> models.DecimalField:
    return models.DecimalField(label, max_digits=16, decimal_places=2, **kwargs)


class PartCategory(TenantOwnedModel):
    name = models.CharField("nome", max_length=80)

    class Meta:
        verbose_name = "categoria de peças"
        verbose_name_plural = "categorias de peças"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "name"], name="inv_category_unique_name"),
        ]

    def __str__(self) -> str:
        return self.name


class Unit(models.TextChoices):
    UN = "UN", "Unidade"
    L = "L", "Litro"
    M = "M", "Metro"
    KG = "KG", "Quilograma"
    JOGO = "JOGO", "Jogo"


class Part(TenantOwnedModel):
    category = models.ForeignKey(
        PartCategory, on_delete=models.PROTECT, null=True, blank=True, related_name="parts"
    )
    sku = models.CharField("código interno (SKU)", max_length=40)
    manufacturer_ref = models.CharField("referência do fabricante", max_length=60, blank=True)
    name = models.CharField("nome", max_length=150)
    brand = models.CharField("marca", max_length=60, blank=True)
    unit = models.CharField("unidade", max_length=4, choices=Unit.choices, default=Unit.UN)
    # Custo médio ponderado (RF-INV-08): só muda pelas entradas de stock.
    average_cost = _money("custo médio", default=0, validators=[MinValueValidator(0)])
    sale_price = _money("preço de venda", default=0, validators=[MinValueValidator(0)])
    min_stock = _qty("stock mínimo", default=0, validators=[MinValueValidator(0)])
    is_active = models.BooleanField("activa", default=True)

    class Meta:
        verbose_name = "peça"
        verbose_name_plural = "peças"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "sku"], name="inv_part_unique_sku"),
            models.CheckConstraint(
                condition=Q(average_cost__gte=0, sale_price__gte=0, min_stock__gte=0),
                name="inv_part_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.sku} · {self.name}"


class StockLevel(TenantOwnedModel):
    """Stock de uma peça numa oficina (cache dos movimentos)."""

    part = models.ForeignKey(Part, on_delete=models.PROTECT, related_name="levels")
    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name="stock_levels")
    quantity = _qty("quantidade", default=0)
    min_stock = _qty("stock mínimo (oficina)", null=True, blank=True)
    location = models.CharField("localização", max_length=60, blank=True)

    class Meta:
        verbose_name = "stock"
        verbose_name_plural = "stock"
        constraints = [
            models.UniqueConstraint(fields=["part", "workshop"], name="inv_level_unique"),
        ]


class MovementType(models.TextChoices):
    ENTRADA = "ENTRADA", "Entrada"
    SAIDA = "SAIDA", "Saída"
    AJUSTE_POS = "AJUSTE_POS", "Ajuste (+)"
    AJUSTE_NEG = "AJUSTE_NEG", "Ajuste (−)"
    TRANSF_SAIDA = "TRANSF_SAIDA", "Transferência (saída)"
    TRANSF_ENTRADA = "TRANSF_ENTRADA", "Transferência (entrada)"
    DEVOLUCAO = "DEVOLUCAO", "Devolução"


# Sinal de cada tipo no stock.
INBOUND = frozenset(
    {
        MovementType.ENTRADA,
        MovementType.AJUSTE_POS,
        MovementType.TRANSF_ENTRADA,
        MovementType.DEVOLUCAO,
    }
)


class ReferenceType(models.TextChoices):
    MANUAL = "MANUAL", "Manual"
    SERVICE_ORDER_ITEM = "SERVICE_ORDER_ITEM", "Linha de OS"
    GOODS_RECEIPT_ITEM = "GOODS_RECEIPT_ITEM", "Recepção de compra"
    STOCK_COUNT = "STOCK_COUNT", "Contagem"
    TRANSFER = "TRANSFER", "Transferência"
    REVERSAL = "REVERSAL", "Correcção"


class StockMovement(TenantOwnedModel):
    """Movimento imutável (RF-INV-04). A quantidade é sempre positiva; o tipo dá o sinal."""

    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name="+")
    part = models.ForeignKey(Part, on_delete=models.PROTECT, related_name="movements")
    movement_type = models.CharField("tipo", max_length=16, choices=MovementType.choices)
    quantity = _qty("quantidade", validators=[MinValueValidator(0)])
    unit_cost = _money("custo unitário", default=0)
    balance_after = _qty("saldo após")
    reference_type = models.CharField(
        "origem", max_length=20, choices=ReferenceType.choices, default=ReferenceType.MANUAL
    )
    reference_id = models.UUIDField(null=True, blank=True)
    transfer_group_id = models.UUIDField(null=True, blank=True)
    reversed_movement = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="reversal"
    )
    reason = models.CharField("motivo", max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "movimento de stock"
        verbose_name_plural = "movimentos de stock"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["part", "workshop", "-created_at"]),
            models.Index(fields=["tenant", "-created_at"]),
            models.Index(fields=["reference_type", "reference_id"]),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="inv_movement_qty_gt_0"),
        ]

    @property
    def signed_quantity(self):
        return self.quantity if self.movement_type in INBOUND else -self.quantity

    def save(self, *args, **kwargs):
        # Imutável: só se cria (as correcções são movimentos inversos).
        if not self._state.adding:
            raise RuntimeError("Movimentos de stock são imutáveis.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Movimentos de stock são imutáveis.")


class CountStatus(models.TextChoices):
    ABERTA = "ABERTA", "Aberta"
    FECHADA = "FECHADA", "Fechada"


class StockCount(TenantOwnedModel):
    """Inventário físico (RF-INV-10): ao fechar, as diferenças geram ajustes."""

    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name="stock_counts")
    status = models.CharField(max_length=8, choices=CountStatus.choices, default=CountStatus.ABERTA)
    notes = models.CharField("notas", max_length=255, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "contagem de stock"
        verbose_name_plural = "contagens de stock"
        ordering = ["-created_at"]
        constraints = [
            # Uma contagem aberta por oficina de cada vez.
            models.UniqueConstraint(
                fields=["workshop"],
                condition=Q(status="ABERTA"),
                name="inv_one_open_count_per_workshop",
            ),
        ]


class StockCountLine(TenantOwnedModel):
    count = models.ForeignKey(StockCount, on_delete=models.CASCADE, related_name="lines")
    part = models.ForeignKey(Part, on_delete=models.PROTECT, related_name="+")
    expected_quantity = _qty("stock no sistema (ao abrir)")
    counted_quantity = _qty("contado", null=True, blank=True)
    adjustment = models.ForeignKey(
        StockMovement, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["part__name"]
        constraints = [
            models.UniqueConstraint(fields=["count", "part"], name="inv_count_line_unique"),
        ]


class ToolCondition(models.TextChoices):
    OPERACIONAL = "OPERACIONAL", "Operacional"
    EM_REPARACAO = "EM_REPARACAO", "Em reparação"
    AVARIADA = "AVARIADA", "Avariada"
    ABATIDA = "ABATIDA", "Abatida"


class Tool(TenantOwnedModel):
    """Ferramentas e equipamentos (RF-INV-09)."""

    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name="tools")
    code = models.CharField("código", max_length=30)
    name = models.CharField("nome", max_length=150)
    condition = models.CharField(
        "estado", max_length=14, choices=ToolCondition.choices, default=ToolCondition.OPERACIONAL
    )
    location = models.CharField("localização", max_length=80, blank=True)
    notes = models.TextField("notas", blank=True)

    class Meta:
        verbose_name = "ferramenta"
        verbose_name_plural = "ferramentas"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "code"], name="inv_tool_unique_code"),
        ]
