import factory

from apps.customers.tests.factories import CustomerFactory
from apps.diagnostics.models import Diagnostic, DiagnosticPhoto
from apps.files.models import StoredFile
from apps.vehicles.tests.factories import VehicleFactory
from apps.workshops.tests.factories import WorkshopFactory


class DiagnosticFactory(factory.django.DjangoModelFactory):
    """Requer `tenant=`; oficina, cliente e veículo coerentes na mesma empresa."""

    class Meta:
        model = Diagnostic

    workshop = factory.SubFactory(WorkshopFactory, tenant=factory.SelfAttribute("..tenant"))
    customer = factory.SubFactory(CustomerFactory, tenant=factory.SelfAttribute("..tenant"))
    vehicle = factory.SubFactory(
        VehicleFactory,
        tenant=factory.SelfAttribute("..tenant"),
        customer=factory.SelfAttribute("..customer"),
    )
    mileage_in = 50_000
    customer_complaint = "Barulho ao travar"


class StoredFileFactory(factory.django.DjangoModelFactory):
    """Só metadados (sem conteúdo no disco): para testes de isolamento e permissões."""

    class Meta:
        model = StoredFile

    module = "diagnostics"
    path = factory.Sequence(lambda n: f"tests/foto-{n}.jpg")
    content_type = "image/jpeg"
    size = 1024


class DiagnosticPhotoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = DiagnosticPhoto

    diagnostic = factory.SubFactory(DiagnosticFactory, tenant=factory.SelfAttribute("..tenant"))
    file = factory.SubFactory(StoredFileFactory, tenant=factory.SelfAttribute("..tenant"))
