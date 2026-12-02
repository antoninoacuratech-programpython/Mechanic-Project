"""Endurecimento de segurança: força bruta, reutilização de refresh, admin,
ordenação por campos escondidos, filtros mal formados e tamanho do pedido."""

from datetime import timedelta

import pytest
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from apps.accounts.models import Role
from apps.core.audit import client_ip
from apps.core.models import AuditLog
from apps.mechanics.models import Mechanic

from .factories import UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = "palavra-passe-de-teste"
LOGIN = reverse("accounts:auth-login")
REFRESH = reverse("accounts:auth-refresh")
ME = reverse("accounts:auth-me")


@pytest.fixture
def staff():
    return UserFactory(email="ana@oficina.ao", role=Role.RECEPTIONIST)


def login(client, password=PASSWORD, **extra):
    return client.post(
        LOGIN,
        {"email": "ana@oficina.ao", "password": password, "client": "mobile"},
        format="json",
        **extra,
    )


# --- Força bruta -----------------------------------------------------------------------


def test_spoofed_forwarded_for_does_not_reset_lockout(api_client, staff):
    """Sem proxy de confiança o X-Forwarded-For é ignorado: trocar o cabeçalho
    em cada pedido não cria um contador novo."""
    for n in range(5):
        login(api_client, "errada", HTTP_X_FORWARDED_FOR=f"10.0.0.{n}")
    assert login(api_client, HTTP_X_FORWARDED_FOR="10.9.9.9").status_code == 429


@override_settings(LOGIN_MAX_FAILURES=100, LOGIN_MAX_FAILURES_PER_ACCOUNT=6)
def test_account_locks_after_failures_from_many_ips(api_client, staff):
    for n in range(6):
        login(api_client, "errada", REMOTE_ADDR=f"10.0.1.{n}")
    response = login(api_client, REMOTE_ADDR="10.0.2.1")
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "LOGIN_LOCKED"


def test_login_endpoint_is_rate_limited_per_ip(api_client):
    codes = [
        api_client.post(LOGIN, {"email": f"x{n}@x.ao", "password": "y"}, format="json").status_code
        for n in range(11)
    ]
    assert codes[-1] == 429


class _Req:
    def __init__(self, forwarded, remote):
        self.META = {"HTTP_X_FORWARDED_FOR": forwarded, "REMOTE_ADDR": remote}


@pytest.mark.parametrize(
    ("trusted", "forwarded", "expected"),
    [
        (0, "1.1.1.1", "9.9.9.9"),  # sem proxy: ignora o cabeçalho
        (1, "6.6.6.6, 2.2.2.2", "2.2.2.2"),  # o cliente forjou 6.6.6.6; o Nginx viu 2.2.2.2
        (1, "", "9.9.9.9"),
    ],
)
def test_client_ip_only_trusts_configured_proxies(settings, trusted, forwarded, expected):
    settings.TRUSTED_PROXY_COUNT = trusted
    assert client_ip(_Req(forwarded, "9.9.9.9")) == expected


# --- Reutilização de refresh token ----------------------------------------------------


def _age_blacklist(seconds: int) -> None:
    BlacklistedToken.objects.update(blacklisted_at=timezone.now() - timedelta(seconds=seconds))


def test_refresh_reuse_after_grace_ends_all_sessions(api_client, staff):
    first = login(api_client).json()
    rotated = api_client.post(REFRESH, {"refresh": first["refresh"]}, format="json")
    assert rotated.status_code == 200
    _age_blacklist(120)

    replay = api_client.post(REFRESH, {"refresh": first["refresh"]}, format="json")

    assert replay.status_code == 401
    # O par legítimo (ou o atacante) que tinha o token novo também perde a sessão.
    new_refresh = rotated.json()["refresh"]
    assert api_client.post(REFRESH, {"refresh": new_refresh}, format="json").status_code == 401
    assert AuditLog.objects.filter(action="auth.refresh_reuse").exists()


def test_refresh_reuse_within_grace_is_only_rejected(api_client, staff):
    """Dois separadores a renovar ao mesmo tempo não terminam a sessão."""
    first = login(api_client).json()
    rotated = api_client.post(REFRESH, {"refresh": first["refresh"]}, format="json").json()

    assert api_client.post(REFRESH, {"refresh": first["refresh"]}, format="json").status_code == 401
    assert (
        api_client.post(REFRESH, {"refresh": rotated["refresh"]}, format="json").status_code == 200
    )


# --- Admin do Django ------------------------------------------------------------------


def test_admin_login_is_locked_after_failures(client):
    UserFactory(email="root@oficina.ao", role=Role.ADMIN, is_staff=True, is_superuser=True)
    url = reverse("admin:login")
    for _ in range(5):
        client.post(url, {"username": "root@oficina.ao", "password": "errada"})
    response = client.post(url, {"username": "root@oficina.ao", "password": PASSWORD})
    assert response.status_code == 429
    assert AuditLog.objects.filter(action="auth.admin_login_failed").count() == 5


# --- Ordenação e filtros ---------------------------------------------------------------


def test_cannot_order_mechanics_by_hidden_hourly_cost(as_role):
    Mechanic.objects.create(full_name="Barato", hourly_cost=100)
    Mechanic.objects.create(full_name="Caro", hourly_cost=9000)
    url = reverse("mechanics:mechanic-list")
    names = [
        m["full_name"]
        for m in as_role(Role.RECEPTIONIST).get(url, {"ordering": "-hourly_cost"}).json()["results"]
    ]
    # Ignorado: fica a ordenação por omissão (nome), não a do custo.
    assert names == sorted(names)


def test_malformed_filter_value_is_400_not_500(as_role):
    response = as_role(Role.ADMIN).get(reverse("service_orders:order-list"), {"vehicle": "abc"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


# --- Tamanho do pedido ------------------------------------------------------------------


@override_settings(MAX_REQUEST_BODY_BYTES=1024)
def test_oversized_request_rejected_before_reading_body(as_role):
    response = as_role(Role.ADMIN).post(
        reverse("customers:customer-list"), {"name": "x" * 5000}, format="json"
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
