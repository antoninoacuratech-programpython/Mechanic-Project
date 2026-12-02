from datetime import UTC, datetime, timedelta

import factory

from apps.mechanics.models import Absence, Mechanic
from apps.workshops.tests.factories import WorkshopFactory


class MechanicFactory(factory.django.DjangoModelFactory):
    """Requer `tenant=` explícito; cria a oficina na mesma empresa."""

    class Meta:
        model = Mechanic

    workshop = factory.SubFactory(WorkshopFactory, tenant=factory.SelfAttribute("..tenant"))
    full_name = factory.Sequence(lambda n: f"Mecânico {n}")


class AbsenceFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Absence

    mechanic = factory.SubFactory(MechanicFactory, tenant=factory.SelfAttribute("..tenant"))
    start_at = factory.Sequence(lambda n: datetime(2026, 12, 1, 8, tzinfo=UTC) + timedelta(days=n))
    end_at = factory.LazyAttribute(lambda o: o.start_at + timedelta(hours=4))
