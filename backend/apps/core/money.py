"""Valores monetários (ADR-0008): Decimal, 2 casas, arredondamento ROUND_HALF_UP."""

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def money(value) -> Decimal:
    """Arredonda a 2 casas (meio para cima). Aceita Decimal, int ou str."""
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def line_amounts(
    quantity: Decimal, unit_price: Decimal, discount: Decimal, tax_rate: Decimal
) -> tuple[Decimal, Decimal, Decimal]:
    """Base, imposto e total de uma linha, arredondados por linha (ADR-0008).

    base = quantidade × preço − desconto (nunca negativa)
    imposto = base × taxa / 100
    """
    base = money(Decimal(quantity) * Decimal(unit_price) - Decimal(discount))
    if base < ZERO:
        base = ZERO
    tax = money(base * Decimal(tax_rate) / Decimal(100))
    return base, tax, base + tax
