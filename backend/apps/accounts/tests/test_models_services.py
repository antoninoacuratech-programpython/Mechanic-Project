from io import StringIO

import pytest
from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command
from django.db import IntegrityError

from apps.accounts import services
from apps.accounts.models import Role, User
from apps.core.exceptions import DomainError

from .factories import UserFactory

pytestmark = pytest.mark.django_db


# --- Utilizador ----------------------------------------------------------------


def test_custom_user_model_is_active():
    assert get_user_model() is User


def test_user_uses_uuid_and_lowercase_email():
    user = services.create_user(email="  Ana.Silva@Exemplo.AO ", password="x" * 12)

    assert user.email == "ana.silva@exemplo.ao"
    assert len(str(user.id)) == 36
    assert user.token_version == 0


def test_create_user_defaults_to_receptionist():
    user = services.create_user(email="ana@exemplo.ao", password="x" * 12)

    assert user.role == Role.RECEPTIONIST
    assert not user.is_staff and not user.is_superuser


def test_create_user_with_role_and_trimmed_names():
    user = services.create_user(
        email="rui@exemplo.ao",
        password="x" * 12,
        role=Role.MECHANIC,
        first_name="  Rui ",
        last_name=" Costa ",
        phone=" 923000000 ",
    )

    assert user.role == Role.MECHANIC
    assert (user.first_name, user.last_name, user.phone) == ("Rui", "Costa", "923000000")
    assert user.full_name == "Rui Costa"


def test_full_name_falls_back_to_email():
    user = UserFactory(email="sem.nome@exemplo.ao", first_name="", last_name="")

    assert user.full_name == "sem.nome@exemplo.ao"


def test_invalid_role_is_rejected():
    with pytest.raises(DomainError) as exc:
        services.create_user(email="deus@exemplo.ao", role="DEUS")

    assert exc.value.get_codes() == "INVALID_ROLE"
    assert exc.value.status_code == 400


def test_login_is_case_insensitive():
    services.create_user(email="ana@exemplo.ao", password="palavra-passe-segura")

    user = authenticate(username="ANA@Exemplo.ao", password="palavra-passe-segura")

    assert user is not None
    assert user.email == "ana@exemplo.ao"


def test_duplicate_email_rejected_by_service():
    services.create_user(email="ana@exemplo.ao")

    with pytest.raises(DomainError) as exc:
        services.create_user(email="ANA@exemplo.ao")

    assert exc.value.get_codes() == "USER_EMAIL_EXISTS"


def test_case_variant_email_blocked_by_database_constraint():
    UserFactory(email="ana@exemplo.ao")

    # Contorna o manager de propósito: a constraint da BD é a última barreira.
    with pytest.raises(IntegrityError):
        User.objects.bulk_create([User(email="ANA@exemplo.ao")])


def test_user_without_password_cannot_log_in():
    user = services.create_user(email="sem.senha@exemplo.ao")

    assert not user.has_usable_password()


# --- Superutilizador ---------------------------------------------------------------


def test_superuser_is_admin_with_django_admin_access():
    admin = User.objects.create_superuser(email="root@oficina.ao", password="x" * 12)

    assert admin.role == Role.ADMIN
    assert admin.is_staff and admin.is_superuser


def test_superuser_role_cannot_be_overridden():
    admin = User.objects.create_superuser(
        email="root@oficina.ao", password="x" * 12, role=Role.MECHANIC
    )

    assert admin.role == Role.ADMIN


def test_createsuperuser_command_creates_admin(monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "Palavra-Passe-Admin-2026")

    call_command("createsuperuser", interactive=False, email="Root@Oficina.ao", stdout=StringIO())

    admin = User.objects.get(email="root@oficina.ao")
    assert admin.role == Role.ADMIN
    assert admin.is_staff and admin.is_superuser
    assert admin.check_password("Palavra-Passe-Admin-2026")


# --- Sessões -------------------------------------------------------------------------


def test_revoke_all_sessions_increments_token_version():
    user = UserFactory()

    services.revoke_all_sessions(user)
    services.revoke_all_sessions(user)

    assert user.token_version == 2
    user.refresh_from_db()
    assert user.token_version == 2
