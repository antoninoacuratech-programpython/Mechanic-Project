import factory

from apps.workshops.models import Workshop


class WorkshopFactory(factory.django.DjangoModelFactory):
    """Requer `tenant=` explícito: nunca cria empresas implicitamente."""

    class Meta:
        model = Workshop

    name = factory.Sequence(lambda n: f"Oficina {n}")
    code = factory.Sequence(lambda n: f"OF{n}")
    province = "Luanda"
