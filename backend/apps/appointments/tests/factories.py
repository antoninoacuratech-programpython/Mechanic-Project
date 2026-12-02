from datetime import UTC, datetime, timedelta

import factory

from apps.appointments.models import Appointment
from apps.customers.tests.factories import CustomerFactory
from apps.vehicles.tests.factories import VehicleFactory
from apps.workshops.tests.factories import WorkshopFactory


class AppointmentFactory(factory.django.DjangoModelFactory):
    """Requer `tenant=`; cria oficina, cliente e veículo coerentes na mesma empresa."""

    class Meta:
        model = Appointment

    workshop = factory.SubFactory(WorkshopFactory, tenant=factory.SelfAttribute("..tenant"))
    customer = factory.SubFactory(CustomerFactory, tenant=factory.SelfAttribute("..tenant"))
    vehicle = factory.SubFactory(
        VehicleFactory,
        tenant=factory.SelfAttribute("..tenant"),
        customer=factory.SelfAttribute("..customer"),
    )
    service = "Revisão geral"
    start_at = factory.Sequence(lambda n: datetime(2026, 12, 1, 8, tzinfo=UTC) + timedelta(days=n))
    end_at = factory.LazyAttribute(lambda o: o.start_at + timedelta(hours=1))
