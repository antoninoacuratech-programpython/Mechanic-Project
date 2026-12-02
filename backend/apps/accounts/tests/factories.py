import factory

from apps.accounts.models import User


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User
        django_get_or_create = ("email",)

    email = factory.Sequence(lambda n: f"utilizador{n}@exemplo.ao")
    first_name = "Ana"
    role = "RECEPTIONIST"
    last_name = "Silva"
    password = factory.django.Password("palavra-passe-de-teste")
