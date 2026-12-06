"""Fixtures partilhadas por todos os testes do backend."""

import pytest
from rest_framework.test import APIClient


@pytest.fixture(autouse=True)
def _clear_cache():
    """Cache limpa em cada teste: contadores de bloqueio de login e limites de
    pedidos (throttling) não passam de um teste para outro."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def client_for():
    """Cliente autenticado com tokens reais (percorre a autenticação completa).

    Não usa `force_authenticate`: esse atalho saltaria a verificação da versão
    do token, que os testes de sessão têm de cobrir.
    """
    from apps.accounts.tokens import ClientType, issue_tokens

    def make(user) -> APIClient:
        client = APIClient()
        tokens = issue_tokens(user, ClientType.MOBILE)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens.access}")
        return client

    return make


@pytest.fixture
def oficina(db):
    """A oficina, com IVA configurado (necessário para orçamentos)."""
    from decimal import Decimal

    from apps.core.models import Oficina

    oficina = Oficina.get()
    oficina.default_vat_rate = Decimal("14.00")
    oficina.save()
    return oficina


@pytest.fixture
def admin_user(db):
    from apps.accounts.models import Role
    from apps.accounts.tests.factories import UserFactory

    return UserFactory(email="admin@oficina.ao", role=Role.ADMIN)


@pytest.fixture
def receptionist_user(db):
    from apps.accounts.models import Role
    from apps.accounts.tests.factories import UserFactory

    # Limite de desconto típico do balcão; acima dele o gerente aprova.
    return UserFactory(email="rececao@oficina.ao", role=Role.RECEPTIONIST, discount_limit=5)


@pytest.fixture
def mechanic_user(db):
    """Utilizador com perfil Mecânico ligado a uma ficha de mecânico."""
    from apps.accounts.models import Role
    from apps.accounts.tests.factories import UserFactory
    from apps.mechanics.models import Mechanic

    user = UserFactory(email="mecanico@oficina.ao", role=Role.MECHANIC)
    Mechanic.objects.create(user=user, full_name="Mecânico de Teste")
    return user


@pytest.fixture
def as_role(client_for, admin_user, receptionist_user, mechanic_user):
    """`as_role("ADMIN")` → cliente autenticado com esse perfil."""
    users = {
        "ADMIN": admin_user,
        "RECEPTIONIST": receptionist_user,
        "MECHANIC": mechanic_user,
    }

    def make(role: str) -> APIClient:
        if role not in users:
            from apps.accounts.tests.factories import UserFactory

            users[role] = UserFactory(email=f"{role.lower()}@oficina.ao", role=role)
        return client_for(users[role])

    return make
