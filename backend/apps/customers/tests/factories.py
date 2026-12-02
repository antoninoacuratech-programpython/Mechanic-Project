import factory

from apps.customers.models import Customer, CustomerContact, CustomerType


class CustomerFactory(factory.django.DjangoModelFactory):
    """Requer `tenant=` explícito."""

    class Meta:
        model = Customer

    customer_type = CustomerType.INDIVIDUAL
    name = factory.Sequence(lambda n: f"Cliente {n}")
    phone = factory.Sequence(lambda n: f"+24492{n:07d}")


class CustomerContactFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = CustomerContact

    customer = factory.SubFactory(CustomerFactory, tenant=factory.SelfAttribute("..tenant"))
    name = factory.Sequence(lambda n: f"Contacto {n}")
