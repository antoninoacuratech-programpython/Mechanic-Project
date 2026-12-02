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

    Não usa `force_authenticate`: esse atalho saltaria a resolução da empresa
    activa e da membership, que é precisamente o que os testes têm de cobrir.
    """
    from apps.accounts.tokens import ClientType, issue_tokens

    def make(user, membership=None) -> APIClient:
        client = APIClient()
        tokens = issue_tokens(user, membership, ClientType.MOBILE)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens.access}")
        return client

    return make
