from datetime import timedelta

import factory
from django.utils import timezone

from apps.customers.tests.factories import CustomerFactory
from apps.service_orders.models import (
    Quote,
    ServiceCatalogItem,
    ServiceCategory,
    ServiceOrder,
    ServiceOrderTask,
)
from apps.vehicles.tests.factories import VehicleFactory


class _Parties(factory.django.DjangoModelFactory):
    """Cliente e veículo coerentes (o veículo pertence ao cliente)."""

    class Meta:
        abstract = True

    customer = factory.SubFactory(CustomerFactory)
    vehicle = factory.SubFactory(VehicleFactory, customer=factory.SelfAttribute("..customer"))


class ServiceOrderFactory(_Parties):
    class Meta:
        model = ServiceOrder

    number = factory.Sequence(lambda n: f"OS-TST-2026-{n:06d}")
    mileage_in = 10_000


class QuoteFactory(_Parties):
    class Meta:
        model = Quote

    number = factory.Sequence(lambda n: f"ORC-TST-2026-{n:06d}")
    valid_until = factory.LazyFunction(lambda: timezone.localdate() + timedelta(days=15))


class ServiceCategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ServiceCategory

    name = factory.Sequence(lambda n: f"Categoria {n}")


class CatalogItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ServiceCatalogItem

    name = factory.Sequence(lambda n: f"Serviço {n}")
    default_price = 10_000


class TaskFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ServiceOrderTask

    service_order = factory.SubFactory(ServiceOrderFactory)
    mechanic = factory.SubFactory("apps.mechanics.tests.factories.MechanicFactory")
    title = "Substituir pastilhas"
