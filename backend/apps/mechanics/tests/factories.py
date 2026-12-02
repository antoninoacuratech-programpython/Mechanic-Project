from datetime import UTC, datetime, timedelta

import factory

from apps.mechanics.models import Absence, Mechanic


class MechanicFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Mechanic

    full_name = factory.Sequence(lambda n: f"Mecânico {n}")


class AbsenceFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Absence

    mechanic = factory.SubFactory(MechanicFactory)
    start_at = factory.Sequence(lambda n: datetime(2026, 12, 1, 8, tzinfo=UTC) + timedelta(days=n))
    end_at = factory.LazyAttribute(lambda o: o.start_at + timedelta(hours=4))
