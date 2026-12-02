import factory

from apps.inventory.models import Part, PartCategory, StockCount, StockLevel, Tool
from apps.workshops.tests.factories import WorkshopFactory


class PartCategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PartCategory

    name = factory.Sequence(lambda n: f"Categoria {n}")


class PartFactory(factory.django.DjangoModelFactory):
    """Requer `tenant=`."""

    class Meta:
        model = Part

    sku = factory.Sequence(lambda n: f"P{n:05d}")
    name = factory.Sequence(lambda n: f"Peça {n}")
    sale_price = 5000


class StockLevelFactory(factory.django.DjangoModelFactory):
    """Só a cache (sem movimentos): para isolamento e listagens."""

    class Meta:
        model = StockLevel

    part = factory.SubFactory(PartFactory, tenant=factory.SelfAttribute("..tenant"))
    workshop = factory.SubFactory(WorkshopFactory, tenant=factory.SelfAttribute("..tenant"))
    quantity = 0


class StockCountFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = StockCount

    workshop = factory.SubFactory(WorkshopFactory, tenant=factory.SelfAttribute("..tenant"))


class ToolFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Tool

    workshop = factory.SubFactory(WorkshopFactory, tenant=factory.SelfAttribute("..tenant"))
    code = factory.Sequence(lambda n: f"F{n:04d}")
    name = factory.Sequence(lambda n: f"Ferramenta {n}")
