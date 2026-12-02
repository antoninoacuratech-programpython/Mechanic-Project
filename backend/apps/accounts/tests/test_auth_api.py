"""Testes da API de autenticação (Tarefa 2.2, critérios de 01_REQUIREMENTS.md §5.2)."""

from datetime import timedelta

import jwt
import pytest
from django.conf import settings
from django.urls import reverse
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts import services
from apps.accounts.models import Role, User
from apps.accounts.permissions_registry import permissions_for_role

from .factories import UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = "palavra-passe-de-teste"
LOGIN = reverse("accounts:auth-login")
REFRESH = reverse("accounts:auth-refresh")
LOGOUT = reverse("accounts:auth-logout")
ME = reverse("accounts:auth-me")
COOKIE = settings.AUTH_REFRESH_COOKIE_NAME


@pytest.fixture
def staff():
    """Recepcionista da oficina."""
    return UserFactory(email="recepcao@autoluanda.ao", role=Role.RECEPTIONIST)


def login(client, email, password=PASSWORD, kind="web"):
    return client.post(LOGIN, {"email": email, "password": password, "client": kind}, format="json")


def bearer(client, access):
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")


def error_code(response):
    return response.json()["error"]["code"]


# --- Login ---------------------------------------------------------------------


def test_web_login_sets_httponly_cookie_and_hides_refresh(api_client, staff):
    response = login(api_client, "RECEPCAO@autoluanda.ao")

    assert response.status_code == 200
    body = response.json()
    assert "refresh" not in body
    assert body["access"]
    assert body["access_expires_at"]
    assert body["session"]["user"]["email"] == staff.email

    cookie = response.cookies[COOKIE]
    assert cookie["httponly"]
    assert cookie["samesite"] == "Strict"
    assert cookie["path"] == "/api/v1/auth/"
    assert int(cookie["max-age"]) == int(timedelta(days=7).total_seconds())


def test_mobile_login_returns_refresh_in_body_with_longer_lifetime(api_client, staff):
    response = login(api_client, staff.email, kind="mobile")

    assert response.status_code == 200
    assert COOKIE not in response.cookies
    refresh = response.json()["refresh"]
    claims = jwt.decode(refresh, options={"verify_signature": False})
    assert claims["exp"] - claims["iat"] == int(timedelta(days=30).total_seconds())


def test_access_token_carries_only_identifiers(api_client, staff):
    access = login(api_client, staff.email).json()["access"]

    claims = AccessToken(access).payload

    assert claims["user_id"] == str(staff.id)
    assert claims["tv"] == 0
    assert claims["cl"] == "web"
    assert "role" not in claims and "permissions" not in claims


@pytest.mark.parametrize(
    ("role", "label"),
    [
        (Role.ADMIN, "Administrador"),
        (Role.RECEPTIONIST, "Recepcionista"),
        (Role.MECHANIC, "Mecânico"),
    ],
)
def test_session_payload_has_role_label_and_permissions(api_client, role, label):
    user = UserFactory(email="perfil@oficina.ao", role=role, first_name="Rui", last_name="Costa")

    session = login(api_client, user.email).json()["session"]

    assert set(session) == {"user", "role", "role_label", "permissions"}
    assert set(session["user"]) == {"id", "email", "first_name", "last_name", "full_name"}
    assert session["user"]["id"] == str(user.id)
    assert session["user"]["full_name"] == "Rui Costa"
    assert session["role"] == role
    assert session["role_label"] == label
    assert session["permissions"] == permissions_for_role(role)


def test_admin_session_includes_team_permissions(api_client, admin_user):
    permissions = login(api_client, admin_user.email).json()["session"]["permissions"]

    assert {"users.view", "users.manage"} <= set(permissions)


def test_mechanic_session_has_no_team_permissions(api_client, mechanic_user):
    permissions = login(api_client, mechanic_user.email).json()["session"]["permissions"]

    assert "users.view" not in permissions
    assert "users.manage" not in permissions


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
    staff.is_active = False
    staff.save()

    response = login(api_client, staff.email)

    assert response.status_code == 401
    assert error_code(response) == "INVALID_CREDENTIALS"


def test_superuser_logs_in_as_admin(api_client):
    User.objects.create_superuser(email="root@oficina.ao", password=PASSWORD)

    response = login(api_client, "root@oficina.ao")

    assert response.status_code == 200
    session = response.json()["session"]
    assert session["role"] == "ADMIN"
    assert session["permissions"] == permissions_for_role(Role.ADMIN)


def test_login_updates_last_login(api_client, staff):
    assert staff.last_login is None

    login(api_client, staff.email)

    staff.refresh_from_db()
    assert staff.last_login is not None


def test_login_ignores_expired_bearer_header(api_client, staff):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer token.invalido.qualquer")

    assert login(api_client, staff.email).status_code == 200


# --- Refresh e rotação -------------------------------------------------------------


def test_mobile_refresh_rotates_and_old_token_cannot_be_reused(api_client, staff):
    old = login(api_client, staff.email, kind="mobile").json()["refresh"]

    first = api_client.post(REFRESH, {"refresh": old}, format="json")
    reuse = api_client.post(REFRESH, {"refresh": old}, format="json")

    assert first.status_code == 200
    assert first.json()["refresh"] != old
    assert first.json()["session"]["role"] == "RECEPTIONIST"
    assert first.json()["session"]["user"]["id"] == str(staff.id)
    assert reuse.status_code == 401
    assert error_code(reuse) == "TOKEN_NOT_VALID"


def test_mobile_refresh_keeps_mobile_client(api_client, staff):
    old = login(api_client, staff.email, kind="mobile").json()["refresh"]

    response = api_client.post(REFRESH, {"refresh": old}, format="json")

    assert COOKIE not in response.cookies
    claims = jwt.decode(response.json()["refresh"], options={"verify_signature": False})
    assert claims["cl"] == "mobile"


def test_web_refresh_uses_cookie_with_csrf_header(api_client, staff):
    login(api_client, staff.email)

    response = api_client.post(REFRESH, {}, format="json", HTTP_X_REQUESTED_WITH="SysMach")

    assert response.status_code == 200
    assert "refresh" not in response.json()
    assert response.cookies[COOKIE].value  # cookie rodado


def test_web_refresh_without_csrf_header_is_refused(api_client, staff):
    login(api_client, staff.email)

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


def test_refresh_of_deactivated_user_is_401(api_client, staff):
    refresh = login(api_client, staff.email, kind="mobile").json()["refresh"]
    User.objects.filter(pk=staff.pk).update(is_active=False)

    response = api_client.post(REFRESH, {"refresh": refresh}, format="json")

    assert response.status_code == 401
    assert error_code(response) == "TOKEN_NOT_VALID"


# --- Logout e revogação -------------------------------------------------------------


def test_logout_invalidates_refresh_and_clears_cookie(api_client, staff):
    refresh = login(api_client, staff.email, kind="mobile").json()["refresh"]

    response = api_client.post(LOGOUT, {"refresh": refresh}, format="json")

    assert response.status_code == 204
    assert response.cookies[COOKIE].value == ""
    assert api_client.post(REFRESH, {"refresh": refresh}, format="json").status_code == 401


def test_web_logout_requires_csrf_header(api_client, staff):
    login(api_client, staff.email)

    refused = api_client.post(LOGOUT, {}, format="json")
    accepted = api_client.post(LOGOUT, {}, format="json", HTTP_X_REQUESTED_WITH="SysMach")

    assert refused.status_code == 403
    assert error_code(refused) == "CSRF_CHECK_FAILED"
    assert accepted.status_code == 204


def test_logout_is_idempotent(api_client):
    assert api_client.post(LOGOUT, {"refresh": "lixo"}, format="json").status_code == 204


def test_revoke_all_sessions_invalidates_access_and_refresh(api_client, staff):
    body = login(api_client, staff.email, kind="mobile").json()
    services.revoke_all_sessions(staff)
    bearer(api_client, body["access"])

    me = api_client.get(ME)
    api_client.credentials()
    refresh = api_client.post(REFRESH, {"refresh": body["refresh"]}, format="json")

    assert staff.token_version == 1
    assert me.status_code == 401
    assert error_code(me) == "SESSION_REVOKED"
    assert refresh.status_code == 401
    assert error_code(refresh) == "SESSION_REVOKED"


def test_deactivated_user_access_token_stops_working(api_client, staff):
    bearer(api_client, login(api_client, staff.email).json()["access"])
    User.objects.filter(pk=staff.pk).update(is_active=False)

    assert api_client.get(ME).status_code == 401


# --- Me e tokens inválidos ------------------------------------------------------


def test_me_returns_session_payload(client_for, mechanic_user):
    response = client_for(mechanic_user).get(ME)

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == mechanic_user.email
    assert body["role"] == "MECHANIC"
    assert body["role_label"] == "Mecânico"
    assert body["permissions"] == permissions_for_role(Role.MECHANIC)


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
    bearer(api_client, login(api_client, staff.email).json()["access"])
    User.objects.filter(pk=staff.pk).update(role=Role.MECHANIC)

    body = api_client.get(ME).json()

    assert body["role"] == "MECHANIC"
    assert body["permissions"] == permissions_for_role(Role.MECHANIC)
