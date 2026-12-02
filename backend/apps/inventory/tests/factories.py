import factory

from apps.inventory.models import Part, PartCategory, StockCount, Tool


class PartCategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PartCategory

    name = factory.Sequence(lambda n: f"Categoria {n}")


class PartFactory(factory.django.DjangoModelFactory):
    """Peça sem stock: o stock entra por `services.receive_stock` (movimentos)."""

    class Meta:
        model = Part

    sku = factory.Sequence(lambda n: f"P{n:05d}")
    name = factory.Sequence(lambda n: f"Peça {n}")
    sale_price = 5000


class StockCountFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = StockCount


class ToolFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Tool

    code = factory.Sequence(lambda n: f"F{n:04d}")
    name = factory.Sequence(lambda n: f"Ferramenta {n}")
