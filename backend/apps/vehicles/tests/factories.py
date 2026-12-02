import factory

from apps.customers.tests.factories import CustomerFactory
from apps.vehicles.models import Vehicle
from apps.vehicles.services import normalize_plate


class VehicleFactory(factory.django.DjangoModelFactory):
    """Requer `tenant=` explícito; cria o cliente na mesma empresa."""

    class Meta:
        model = Vehicle

    customer = factory.SubFactory(CustomerFactory, tenant=factory.SelfAttribute("..tenant"))
    plate = factory.Sequence(lambda n: f"LD-{n:02d}-{n % 100:02d}-AB")
    plate_normalized = factory.LazyAttribute(lambda o: normalize_plate(o.plate))
    make = "Toyota"
    model = "Corolla"
