import factory

from apps.customers.tests.factories import CustomerFactory
from apps.diagnostics.models import Diagnostic, DiagnosticPhoto
from apps.files.models import StoredFile
from apps.vehicles.tests.factories import VehicleFactory


class DiagnosticFactory(factory.django.DjangoModelFactory):
    """Cliente e veículo coerentes (o veículo pertence ao cliente)."""

    class Meta:
        model = Diagnostic

    customer = factory.SubFactory(CustomerFactory)
    vehicle = factory.SubFactory(VehicleFactory, customer=factory.SelfAttribute("..customer"))
    mileage_in = 50_000
    customer_complaint = "Barulho ao travar"


class StoredFileFactory(factory.django.DjangoModelFactory):
    """Só metadados (sem conteúdo no disco): para testes de âmbito e permissões."""

    class Meta:
        model = StoredFile

    module = "diagnostics"
    path = factory.Sequence(lambda n: f"tests/foto-{n}.jpg")
    content_type = "image/jpeg"
    size = 1024


class DiagnosticPhotoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = DiagnosticPhoto

    diagnostic = factory.SubFactory(DiagnosticFactory)
    file = factory.SubFactory(StoredFileFactory)
