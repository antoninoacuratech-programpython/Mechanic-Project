"""Testes da API de autenticação (Tarefa 2.2, critérios de 01_REQUIREMENTS.md §5.2)."""

from datetime import timedelta

import jwt
import pytest
from django.conf import settings
from django.urls import reverse
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts import services
from apps.accounts.models import Role, User
from apps.tenants.models import TenantStatus
from apps.tenants.tests.factories import TenantFactory

from .factories import UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = "palavra-passe-de-teste"
LOGIN = reverse("accounts:auth-login")
REFRESH = reverse("accounts:auth-refresh")
SELECT = reverse("accounts:auth-select-tenant")
LOGOUT = reverse("accounts:auth-logout")
ME = reverse("accounts:auth-me")
COOKIE = settings.AUTH_REFRESH_COOKIE_NAME


@pytest.fixture
def staff():
    """Recepcionista com uma única empresa."""
    tenant = TenantFactory(trade_name="Auto Luanda")
    user = UserFactory(email="recepcao@autoluanda.ao")
    membership = services.add_membership(tenant=tenant, user=user, role=Role.RECEPTIONIST)
    return user, membership


def login(client, email, password=PASSWORD, kind="web"):
    return client.post(LOGIN, {"email": email, "password": password, "client": kind}, format="json")


def bearer(client, access):
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")


def error_code(response):
    return response.json()["error"]["code"]


# --- Login ---------------------------------------------------------------------


def test_web_login_sets_httponly_cookie_and_hides_refresh(api_client, staff):
    user, membership = staff

    response = login(api_client, "RECEPCAO@autoluanda.ao")

    assert response.status_code == 200
    body = response.json()
    assert "refresh" not in body
    assert body["access"]
    session = body["session"]
    assert session["user"]["email"] == user.email
    assert session["active_membership"]["id"] == str(membership.id)
    assert session["active_membership"]["tenant"]["trade_name"] == "Auto Luanda"
    assert session["requires_tenant_selection"] is False

    cookie = response.cookies[COOKIE]
    assert cookie["httponly"]
    assert cookie["samesite"] == "Strict"
    assert cookie["path"] == "/api/v1/auth/"
    assert int(cookie["max-age"]) == int(timedelta(days=7).total_seconds())


def test_mobile_login_returns_refresh_in_body_with_longer_lifetime(api_client, staff):
    response = login(api_client, staff[0].email, kind="mobile")

    assert response.status_code == 200
    assert COOKIE not in response.cookies
    refresh = response.json()["refresh"]
    claims = jwt.decode(refresh, options={"verify_signature": False})
    assert claims["exp"] - claims["iat"] == int(timedelta(days=30).total_seconds())


def test_access_token_carries_only_identifiers(api_client, staff):
    user, membership = staff
    access = login(api_client, user.email).json()["access"]

    claims = AccessToken(access).payload

    assert claims["user_id"] == str(user.id)
    assert claims["mid"] == str(membership.id)
    assert claims["tv"] == 0
    assert "role" not in claims and "tenant" not in claims


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("recepcao@autoluanda.ao", "errada-errada"),
        ("nao.existe@autoluanda.ao", PASSWORD),
    ],
)
def test_invalid_credentials_give_identical_generic_error(api_client, staff, email, password):
    response = login(api_client, email, password)

    assert response.status_code == 401
    assert error_code(response) == "INVALID_CREDENTIALS"
    assert response.json()["error"]["message"] == "E-mail ou palavra-passe incorrectos."


def test_inactive_user_gets_same_error_as_wrong_password(api_client, staff):
    user = staff[0]
    user.is_active = False
    user.save()

    response = login(api_client, user.email)

    assert response.status_code == 401
    assert error_code(response) == "INVALID_CREDENTIALS"


def test_user_without_company_cannot_log_in(api_client):
    UserFactory(email="solto@exemplo.ao")

    response = login(api_client, "solto@exemplo.ao")

    assert response.status_code == 403
    assert error_code(response) == "NO_MEMBERSHIP"


def test_user_of_suspended_company_cannot_log_in(api_client, staff):
    tenant = staff[1].tenant
    tenant.status = TenantStatus.SUSPENSA
    tenant.save()

    response = login(api_client, staff[0].email)

    assert response.status_code == 403
    assert error_code(response) == "TENANT_SUSPENDED"


def test_platform_admin_logs_in_without_company(api_client):
    User.objects.create_superuser(email="root@mecanicapro.ao", password=PASSWORD)

    response = login(api_client, "root@mecanicapro.ao")

    session = response.json()["session"]
    assert response.status_code == 200
    assert session["user"]["is_platform_admin"] is True
    assert session["active_membership"] is None
    assert session["requires_tenant_selection"] is False


def test_login_ignores_expired_bearer_header(api_client, staff):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer token.invalido.qualquer")

    assert login(api_client, staff[0].email).status_code == 200


# --- Escolha de empresa ----------------------------------------------------------


@pytest.fixture
def customer_of_two():
    user = UserFactory(email="cliente@exemplo.ao")
    first = services.add_membership(
        tenant=TenantFactory(trade_name="Oficina A"), user=user, role=Role.CUSTOMER
    )
    second = services.add_membership(
        tenant=TenantFactory(trade_name="Oficina B"), user=user, role=Role.CUSTOMER
    )
    return user, first, second


def test_several_companies_require_selection(api_client, customer_of_two):
    response = login(api_client, "cliente@exemplo.ao")

    session = response.json()["session"]
    assert session["requires_tenant_selection"] is True
    assert session["active_membership"] is None
    assert {m["tenant"]["trade_name"] for m in session["memberships"]} == {"Oficina A", "Oficina B"}


def test_select_own_company(api_client, customer_of_two):
    _, _, second = customer_of_two
    bearer(api_client, login(api_client, "cliente@exemplo.ao").json()["access"])

    response = api_client.post(SELECT, {"membership_id": str(second.id)}, format="json")

    assert response.status_code == 200
    assert response.json()["session"]["active_membership"]["id"] == str(second.id)
    bearer(api_client, response.json()["access"])
    assert api_client.get(ME).json()["active_membership"]["tenant"]["trade_name"] == "Oficina B"


def test_cannot_select_another_users_membership(api_client, customer_of_two, staff):
    foreign_membership = staff[1]
    bearer(api_client, login(api_client, "cliente@exemplo.ao").json()["access"])

    response = api_client.post(SELECT, {"membership_id": str(foreign_membership.id)}, format="json")

    assert response.status_code == 404
    assert error_code(response) == "MEMBERSHIP_NOT_FOUND"


def test_cannot_select_suspended_company(api_client, customer_of_two):
    _, first, _ = customer_of_two
    bearer(api_client, login(api_client, "cliente@exemplo.ao").json()["access"])
    first.tenant.status = TenantStatus.SUSPENSA
    first.tenant.save()

    response = api_client.post(SELECT, {"membership_id": str(first.id)}, format="json")

    assert response.status_code == 403
    assert error_code(response) == "TENANT_SUSPENDED"


def test_select_tenant_requires_authentication(api_client, customer_of_two):
    response = api_client.post(SELECT, {"membership_id": str(customer_of_two[1].id)}, format="json")

    assert response.status_code == 401


# --- Refresh e rotação -------------------------------------------------------------


def test_mobile_refresh_rotates_and_old_token_cannot_be_reused(api_client, staff):
    old = login(api_client, staff[0].email, kind="mobile").json()["refresh"]

    first = api_client.post(REFRESH, {"refresh": old}, format="json")
    reuse = api_client.post(REFRESH, {"refresh": old}, format="json")

    assert first.status_code == 200
    assert first.json()["refresh"] != old
    assert first.json()["session"]["active_membership"]["id"] == str(staff[1].id)
    assert reuse.status_code == 401
    assert error_code(reuse) == "TOKEN_NOT_VALID"


def test_web_refresh_uses_cookie_with_csrf_header(api_client, staff):
    login(api_client, staff[0].email)

    response = api_client.post(REFRESH, {}, format="json", HTTP_X_REQUESTED_WITH="SysMach")

    assert response.status_code == 200
    assert response.cookies[COOKIE].value  # cookie rodado


def test_web_refresh_without_csrf_header_is_refused(api_client, staff):
    login(api_client, staff[0].email)

    response = api_client.post(REFRESH, {}, format="json")

    assert response.status_code == 403
    assert error_code(response) == "CSRF_CHECK_FAILED"


def test_refresh_without_token_is_401(api_client):
    response = api_client.post(REFRESH, {}, format="json")

    assert response.status_code == 401
    assert error_code(response) == "TOKEN_NOT_VALID"


def test_garbage_refresh_is_401(api_client):
    response = api_client.post(REFRESH, {"refresh": "nao-e-um-token"}, format="json")

    assert response.status_code == 401
    assert error_code(response) == "TOKEN_NOT_VALID"


# --- Logout e revogação -------------------------------------------------------------


def test_logout_invalidates_refresh_and_clears_cookie(api_client, staff):
    refresh = login(api_client, staff[0].email, kind="mobile").json()["refresh"]

    response = api_client.post(LOGOUT, {"refresh": refresh}, format="json")

    assert response.status_code == 204
    assert response.cookies[COOKIE].value == ""
    assert api_client.post(REFRESH, {"refresh": refresh}, format="json").status_code == 401


def test_logout_is_idempotent(api_client):
    assert api_client.post(LOGOUT, {"refresh": "lixo"}, format="json").status_code == 204


def test_revoke_all_sessions_invalidates_access_and_refresh(api_client, staff):
    body = login(api_client, staff[0].email, kind="mobile").json()
    services.revoke_all_sessions(staff[0])
    bearer(api_client, body["access"])

    me = api_client.get(ME)
    api_client.credentials()
    refresh = api_client.post(REFRESH, {"refresh": body["refresh"]}, format="json")

    assert me.status_code == 401
    assert error_code(me) == "SESSION_REVOKED"
    assert refresh.status_code == 401
    assert error_code(refresh) == "SESSION_REVOKED"


def test_deactivated_membership_ends_session_immediately(api_client, staff):
    bearer(api_client, login(api_client, staff[0].email).json()["access"])
    membership = staff[1]
    membership.is_active = False
    membership.save()

    response = api_client.get(ME)

    assert response.status_code == 401
    assert error_code(response) == "MEMBERSHIP_REVOKED"


def test_company_suspended_after_login_blocks_access(api_client, staff):
    bearer(api_client, login(api_client, staff[0].email).json()["access"])
    tenant = staff[1].tenant
    tenant.status = TenantStatus.SUSPENSA
    tenant.save()

    response = api_client.get(ME)

    assert response.status_code == 403
    assert error_code(response) == "TENANT_SUSPENDED"


def test_deactivated_user_access_token_stops_working(api_client, staff):
    bearer(api_client, login(api_client, staff[0].email).json()["access"])
    User.objects.filter(pk=staff[0].pk).update(is_active=False)

    assert api_client.get(ME).status_code == 401


# --- Me e tokens inválidos ------------------------------------------------------


def test_me_requires_authentication(api_client):
    response = api_client.get(ME)

    assert response.status_code == 401
    assert error_code(response) == "NOT_AUTHENTICATED"


def test_invalid_access_token_message_in_portuguese(api_client):
    bearer(api_client, "isto.nao.e.um.token")

    response = api_client.get(ME)

    assert response.status_code == 401
    assert error_code(response) == "TOKEN_NOT_VALID"
    assert response.json()["error"]["message"] == "A sua sessão expirou. Inicie sessão novamente."


def test_role_change_is_seen_without_new_token(api_client, staff):
    """O perfil é relido da BD: o token não guarda permissões."""
    bearer(api_client, login(api_client, staff[0].email).json()["access"])
    membership = staff[1]
    membership.role = Role.MANAGER
    membership.save()

    assert api_client.get(ME).json()["active_membership"]["role"] == "MANAGER"
