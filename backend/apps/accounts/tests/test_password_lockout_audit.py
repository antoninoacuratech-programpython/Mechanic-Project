"""Bloqueio de login, palavra-passe e auditoria (Tarefa 2.5)."""

import re

import pytest
from django.core import mail
from django.urls import reverse

from apps.accounts import services
from apps.accounts.models import Role
from apps.core.models import AuditLog

from .factories import UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = "palavra-passe-de-teste"
NEW_PASSWORD = "Nova-Palavra-Passe-2026"
LOGIN = reverse("accounts:auth-login")
ME = reverse("accounts:auth-me")
REFRESH = reverse("accounts:auth-refresh")
FORGOT = reverse("accounts:auth-password-forgot")
RESET = reverse("accounts:auth-password-reset")
CHANGE = reverse("accounts:auth-password-change")


@pytest.fixture
def staff():
    return UserFactory(email="ana@oficina.ao", role=Role.RECEPTIONIST)


def login(client, password=PASSWORD, email="ana@oficina.ao", kind="mobile"):
    return client.post(LOGIN, {"email": email, "password": password, "client": kind}, format="json")


# --- Bloqueio por tentativas (RF-ACC-09) ---------------------------------------------


def test_five_failures_lock_even_the_correct_password(api_client, staff):
    for _ in range(5):
        assert login(api_client, "errada").status_code == 401

    locked = login(api_client)

    assert locked.status_code == 429
    assert locked.json()["error"]["code"] == "LOGIN_LOCKED"


def test_successful_login_resets_failure_counter(api_client, staff):
    for _ in range(4):
        login(api_client, "errada")
    assert login(api_client).status_code == 200

    for _ in range(4):
        login(api_client, "errada")
    assert login(api_client).status_code == 200


def test_lockout_is_per_email(api_client, staff):
    for _ in range(5):
        login(api_client, "errada", email="outra@oficina.ao")

    assert login(api_client).status_code == 200


# --- Auditoria (RF-AUD-01..03) --------------------------------------------------------


def test_login_success_and_failure_are_audited(api_client, staff):
    login(api_client, "errada")
    login(api_client)

    failed = AuditLog.objects.get(action="auth.login_failed")
    success = AuditLog.objects.get(action="auth.login")
    assert failed.changes == {"email": "ana@oficina.ao"}
    assert failed.ip_address == "127.0.0.1"
    assert success.actor_email == "ana@oficina.ao"
    assert success.actor_id == staff.id
    assert success.changes == {"client": "mobile"}
    assert success.request_id


def test_audit_log_is_append_only(staff):
    entry = services.audit("teste", actor=staff)

    with pytest.raises(RuntimeError):
        entry.save()
    with pytest.raises(RuntimeError):
        entry.delete()


def test_audit_never_stores_secrets(staff):
    entry = services.audit("teste", actor=staff, changes={"password": "x", "token": "y", "ok": 1})

    assert entry.changes == {"password": "***", "token": "***", "ok": 1}


# --- Recuperação de palavra-passe (RF-ACC-04) -----------------------------------------


def _reset_params_from_email() -> dict:
    match = re.search(r"uid=([\w-]+)&token=([\w-]+)", mail.outbox[-1].body)
    assert match, mail.outbox[-1].body
    return {"uid": match.group(1), "token": match.group(2)}


def test_forgot_password_sends_email_for_existing_account(
    api_client, staff, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(FORGOT, {"email": "ANA@oficina.ao"}, format="json")

    assert response.status_code == 204
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["ana@oficina.ao"]
    assert "reset-password?uid=" in mail.outbox[0].body


def test_forgot_password_same_response_for_unknown_email(
    api_client, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(FORGOT, {"email": "ninguem@oficina.ao"}, format="json")

    assert response.status_code == 204
    assert mail.outbox == []


def test_reset_password_flow_revokes_sessions_and_token_is_single_use(
    api_client, staff, django_capture_on_commit_callbacks
):
    old_refresh = login(api_client).json()["refresh"]
    with django_capture_on_commit_callbacks(execute=True):
        api_client.post(FORGOT, {"email": "ana@oficina.ao"}, format="json")
    params = _reset_params_from_email()

    reset = api_client.post(RESET, {**params, "new_password": NEW_PASSWORD}, format="json")
    reuse = api_client.post(RESET, {**params, "new_password": "Outra-Ainda-2026"}, format="json")

    assert reset.status_code == 204
    assert reuse.status_code == 400
    assert reuse.json()["error"]["code"] == "RESET_TOKEN_INVALID"
    assert login(api_client).status_code == 401
    assert login(api_client, NEW_PASSWORD).status_code == 200
    stale = api_client.post(REFRESH, {"refresh": old_refresh}, format="json")
    assert stale.json()["error"]["code"] == "SESSION_REVOKED"
    assert AuditLog.objects.filter(action="auth.password_reset").count() == 1


def test_reset_rejects_weak_password(api_client, staff, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        api_client.post(FORGOT, {"email": "ana@oficina.ao"}, format="json")

    response = api_client.post(
        RESET, {**_reset_params_from_email(), "new_password": "123"}, format="json"
    )

    assert response.status_code == 400
    assert "new_password" in response.json()["error"]["fields"]


def test_reset_with_forged_token_fails(api_client, staff):
    response = api_client.post(
        RESET, {"uid": "abc", "token": "falso", "new_password": NEW_PASSWORD}, format="json"
    )

    assert response.json()["error"]["code"] == "RESET_TOKEN_INVALID"


def test_forgot_password_is_rate_limited(api_client):
    codes = [
        api_client.post(FORGOT, {"email": f"x{i}@oficina.ao"}, format="json").status_code
        for i in range(6)
    ]

    assert codes[:5] == [204] * 5
    assert codes[5] == 429


# --- Alteração de palavra-passe (RF-ACC-07) ---------------------------------------------


def test_change_password_requires_current_password(api_client, staff):
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login(api_client).json()['access']}")

    response = api_client.post(
        CHANGE, {"current_password": "errada", "new_password": NEW_PASSWORD}, format="json"
    )

    assert response.status_code == 400
    assert "current_password" in response.json()["error"]["fields"]


def test_change_password_ends_all_sessions(api_client, staff):
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login(api_client).json()['access']}")

    response = api_client.post(
        CHANGE, {"current_password": PASSWORD, "new_password": NEW_PASSWORD}, format="json"
    )
    after = api_client.get(ME)

    assert response.status_code == 204
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "SESSION_REVOKED"


def test_change_password_rejects_weak_password(api_client, staff):
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login(api_client).json()['access']}")

    response = api_client.post(
        CHANGE, {"current_password": PASSWORD, "new_password": "1234567890"}, format="json"
    )

    assert response.status_code == 400
    assert "new_password" in response.json()["error"]["fields"]
    staff.refresh_from_db()
    assert staff.token_version == 0


def test_change_password_is_audited_and_new_password_works(api_client, staff):
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login(api_client).json()['access']}")
    api_client.post(
        CHANGE, {"current_password": PASSWORD, "new_password": NEW_PASSWORD}, format="json"
    )
    api_client.credentials()

    entry = AuditLog.objects.get(action="auth.password_changed")
    assert entry.actor_id == staff.id
    assert login(api_client, NEW_PASSWORD).status_code == 200


def test_forgot_password_ignores_inactive_account(
    api_client, staff, django_capture_on_commit_callbacks
):
    staff.is_active = False
    staff.save()

    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(FORGOT, {"email": "ana@oficina.ao"}, format="json")

    assert response.status_code == 204
    assert mail.outbox == []
