from datetime import UTC, datetime, timedelta

import factory

from apps.appointments.models import Appointment
from apps.customers.tests.factories import CustomerFactory
from apps.vehicles.tests.factories import VehicleFactory


class AppointmentFactory(factory.django.DjangoModelFactory):
    """Cria cliente e veículo coerentes (o veículo pertence ao cliente)."""

    class Meta:
        model = Appointment

    customer = factory.SubFactory(CustomerFactory)
    vehicle = factory.SubFactory(VehicleFactory, customer=factory.SelfAttribute("..customer"))
    service = "Revisão geral"
    start_at = factory.Sequence(lambda n: datetime(2026, 12, 1, 8, tzinfo=UTC) + timedelta(days=n))
    end_at = factory.LazyAttribute(lambda o: o.start_at + timedelta(hours=1))
