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
from apps.workshops.tests.factories import WorkshopFactory


class _Parties(factory.django.DjangoModelFactory):
    """Requer `tenant=`; oficina, cliente e veículo coerentes."""

    class Meta:
        abstract = True

    workshop = factory.SubFactory(WorkshopFactory, tenant=factory.SelfAttribute("..tenant"))
    customer = factory.SubFactory(CustomerFactory, tenant=factory.SelfAttribute("..tenant"))
    vehicle = factory.SubFactory(
        VehicleFactory,
        tenant=factory.SelfAttribute("..tenant"),
        customer=factory.SelfAttribute("..customer"),
    )


class ServiceOrderFactory(_Parties):
    class Meta:
        model = ServiceOrder

    number = factory.Sequence(lambda n: f"TST-2026-{n:06d}")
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

    service_order = factory.SubFactory(
        ServiceOrderFactory, tenant=factory.SelfAttribute("..tenant")
    )
    mechanic = factory.SubFactory(
        "apps.mechanics.tests.factories.MechanicFactory",
        tenant=factory.SelfAttribute("..tenant"),
        workshop=factory.SelfAttribute("..service_order.workshop"),
    )
    title = "Substituir pastilhas"
