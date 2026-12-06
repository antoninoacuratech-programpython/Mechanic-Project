"""Gestão da equipa: o Administrador cria e gere os utilizadores da oficina."""

import pytest
from django.urls import reverse

from apps.accounts import services
from apps.accounts.models import Role, User
from apps.core.exceptions import DomainError
from apps.core.models import AuditLog

from .factories import UserFactory

pytestmark = pytest.mark.django_db

MEMBERS = reverse("accounts:member-list")
LOGIN = reverse("accounts:auth-login")
ME = reverse("accounts:auth-me")
PASSWORD = "palavra-passe-de-teste"
NEW_PASSWORD = "Mecanico-Novo-2026"


def member_url(user, name="detail"):
    return reverse(f"accounts:member-{name}", kwargs={"pk": user.pk})


def error_code(response):
    return response.json()["error"]["code"]


def login(client, email, password=PASSWORD):
    return client.post(
        LOGIN, {"email": email, "password": password, "client": "mobile"}, format="json"
    )


def new_member(**overrides):
    return {
        "email": "novo@oficina.ao",
        "password": NEW_PASSWORD,
        "role": "MECHANIC",
        "first_name": "Rui",
        "last_name": "Costa",
        "phone": "923000000",
        **overrides,
    }


# --- Listagem e detalhe ---------------------------------------------------------------


def test_admin_lists_whole_team(as_role, admin_user, receptionist_user, mechanic_user):
    response = as_role("ADMIN").get(MEMBERS)

    assert response.status_code == 200
    emails = {m["email"] for m in response.json()["results"]}
    assert emails == {admin_user.email, receptionist_user.email, mechanic_user.email}


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        ("ADMIN", {"admin@oficina.ao"}),
        ("RECEPTIONIST", {"rececao@oficina.ao"}),
        ("MECHANIC", {"mecanico@oficina.ao", "outro.mecanico@oficina.ao"}),
    ],
)
def test_list_filters_by_role(as_role, role, expected):
    UserFactory(email="outro.mecanico@oficina.ao", role=Role.MECHANIC)

    response = as_role("ADMIN").get(MEMBERS, {"role": role})

    assert response.status_code == 200
    results = response.json()["results"]
    assert {m["email"] for m in results} == expected
    assert {m["role"] for m in results} == {role}


def test_unknown_role_filter_is_ignored(as_role):
    response = as_role("ADMIN").get(MEMBERS, {"role": "DEUS"})

    assert response.status_code == 200
    assert response.json()["count"] == 3


def test_list_includes_inactive_members(as_role, receptionist_user):
    User.objects.filter(pk=receptionist_user.pk).update(is_active=False)

    results = as_role("ADMIN").get(MEMBERS).json()["results"]

    by_email = {m["email"]: m for m in results}
    assert by_email[receptionist_user.email]["is_active"] is False


def test_retrieve_member(as_role, mechanic_user):
    response = as_role("ADMIN").get(member_url(mechanic_user))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(mechanic_user.id)
    assert body["role"] == "MECHANIC"
    assert body["role_label"] == "Mecânico"
    assert "password" not in body
    assert "token_version" not in body


def test_retrieve_unknown_member_is_404(as_role):
    response = as_role("ADMIN").get(
        reverse("accounts:member-detail", kwargs={"pk": "00000000-0000-0000-0000-000000000000"})
    )

    assert response.status_code == 404


@pytest.mark.parametrize("role", ["RECEPTIONIST", "MECHANIC"])
def test_non_admin_cannot_view_team(as_role, admin_user, role):
    client = as_role(role)

    assert client.get(MEMBERS).status_code == 403
    assert client.get(member_url(admin_user)).status_code == 403


def test_team_requires_authentication(api_client):
    assert api_client.get(MEMBERS).status_code == 401


def test_delete_is_not_allowed(as_role, mechanic_user):
    response = as_role("ADMIN").delete(member_url(mechanic_user))

    assert response.status_code == 405
    assert User.objects.filter(pk=mechanic_user.pk).exists()


# --- Criação ------------------------------------------------------------------------


def test_admin_creates_member_with_immediate_access(as_role, admin_user, api_client):
    response = as_role("ADMIN").post(MEMBERS, new_member(email="Novo@Oficina.ao"), format="json")

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "novo@oficina.ao"
    assert body["role"] == "MECHANIC"
    assert body["role_label"] == "Mecânico"
    assert body["full_name"] == "Rui Costa"
    assert body["phone"] == "923000000"
    assert body["is_active"] is True
    assert "password" not in body

    session = login(api_client, "novo@oficina.ao", NEW_PASSWORD)
    assert session.status_code == 200
    assert session.json()["session"]["role"] == "MECHANIC"

    entry = AuditLog.objects.get(action="member.created")
    assert entry.actor_id == admin_user.id
    assert entry.entity_id == body["id"]
    assert entry.changes == {"role": "MECHANIC"}


@pytest.mark.parametrize("role", Role.values)
def test_admin_can_create_every_role(as_role, role):
    response = as_role("ADMIN").post(MEMBERS, new_member(role=role), format="json")

    assert response.status_code == 201
    assert User.objects.get(email="novo@oficina.ao").role == role


@pytest.mark.parametrize("role", ["RECEPTIONIST", "MECHANIC"])
def test_non_admin_cannot_create_member(as_role, role):
    response = as_role(role).post(MEMBERS, new_member(role="ADMIN"), format="json")

    assert response.status_code == 403
    assert error_code(response) == "PERMISSION_DENIED"
    assert not User.objects.filter(email="novo@oficina.ao").exists()


def test_duplicate_email_is_rejected(as_role, receptionist_user):
    response = as_role("ADMIN").post(
        MEMBERS, new_member(email=receptionist_user.email.upper()), format="json"
    )

    assert response.status_code == 409
    assert error_code(response) == "USER_EMAIL_EXISTS"
    assert User.objects.filter(email=receptionist_user.email).count() == 1


def test_weak_password_is_rejected(as_role):
    # Passa o min_length do serializer (8), mas falha os validadores do Django.
    response = as_role("ADMIN").post(MEMBERS, new_member(password="1234567890"), format="json")

    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert not User.objects.filter(email="novo@oficina.ao").exists()


def test_short_password_is_rejected_by_serializer(as_role):
    response = as_role("ADMIN").post(MEMBERS, new_member(password="curta"), format="json")

    assert response.status_code == 400
    assert "password" in response.json()["error"]["fields"]


@pytest.mark.parametrize("missing", ["email", "password", "role", "first_name"])
def test_required_fields(as_role, missing):
    payload = new_member()
    del payload[missing]

    response = as_role("ADMIN").post(MEMBERS, payload, format="json")

    assert response.status_code == 400
    assert missing in response.json()["error"]["fields"]


def test_invalid_role_is_rejected(as_role):
    response = as_role("ADMIN").post(MEMBERS, new_member(role="OWNER"), format="json")

    assert response.status_code == 400
    assert "role" in response.json()["error"]["fields"]


# --- Alteração ----------------------------------------------------------------------


def test_update_names_and_phone_keeps_sessions(as_role, client_for, mechanic_user):
    mechanic_client = client_for(mechanic_user)

    response = as_role("ADMIN").patch(
        member_url(mechanic_user),
        {"first_name": " Joana ", "last_name": "Neto", "phone": "912000000"},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "Joana Neto"
    assert response.json()["phone"] == "912000000"
    mechanic_user.refresh_from_db()
    assert mechanic_user.token_version == 0
    assert mechanic_client.get(ME).status_code == 200


def test_change_role_revokes_sessions_and_is_audited(as_role, client_for, mechanic_user):
    mechanic_client = client_for(mechanic_user)

    response = as_role("ADMIN").patch(
        member_url(mechanic_user), {"role": "RECEPTIONIST"}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["role"] == "RECEPTIONIST"
    assert response.json()["role_label"] == "Recepcionista"
    me = mechanic_client.get(ME)
    assert me.status_code == 401
    assert error_code(me) == "SESSION_REVOKED"
    entry = AuditLog.objects.get(action="member.changed")
    assert entry.changes == {"role": {"from": "MECHANIC", "to": "RECEPTIONIST"}}


def test_same_role_is_a_no_op(as_role, mechanic_user):
    response = as_role("ADMIN").patch(
        member_url(mechanic_user), {"role": "MECHANIC"}, format="json"
    )

    assert response.status_code == 200
    mechanic_user.refresh_from_db()
    assert mechanic_user.token_version == 0
    assert not AuditLog.objects.filter(action="member.changed").exists()


def test_admin_sets_new_password_and_revokes_sessions(
    as_role, client_for, api_client, receptionist_user
):
    receptionist_client = client_for(receptionist_user)

    response = as_role("ADMIN").patch(
        member_url(receptionist_user), {"password": NEW_PASSWORD}, format="json"
    )

    assert response.status_code == 200
    assert "password" not in response.json()
    me = receptionist_client.get(ME)
    assert me.status_code == 401
    assert error_code(me) == "SESSION_REVOKED"
    assert login(api_client, receptionist_user.email).status_code == 401
    assert login(api_client, receptionist_user.email, NEW_PASSWORD).status_code == 200
    entry = AuditLog.objects.get(action="member.changed")
    assert entry.changes == {"password": "***"}


def test_update_rejects_weak_password(as_role, receptionist_user):
    response = as_role("ADMIN").patch(
        member_url(receptionist_user), {"password": "1234567890"}, format="json"
    )

    assert response.status_code == 400
    receptionist_user.refresh_from_db()
    assert receptionist_user.check_password(PASSWORD)
    assert receptionist_user.token_version == 0


def test_admin_cannot_change_own_role(as_role, admin_user):
    response = as_role("ADMIN").patch(member_url(admin_user), {"role": "MECHANIC"}, format="json")

    assert response.status_code == 409
    assert error_code(response) == "SELF_MODIFICATION"
    admin_user.refresh_from_db()
    assert admin_user.role == Role.ADMIN


def test_admin_can_change_own_name(as_role, admin_user):
    response = as_role("ADMIN").patch(
        member_url(admin_user), {"first_name": "Paulo"}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["first_name"] == "Paulo"


def test_admin_can_demote_another_admin(as_role):
    other = UserFactory(email="admin2@oficina.ao", role=Role.ADMIN)

    response = as_role("ADMIN").patch(member_url(other), {"role": "RECEPTIONIST"}, format="json")

    assert response.status_code == 200
    other.refresh_from_db()
    assert other.role == Role.RECEPTIONIST


@pytest.mark.parametrize("role", ["RECEPTIONIST", "MECHANIC"])
def test_non_admin_cannot_update_member(as_role, mechanic_user, role):
    response = as_role(role).patch(member_url(mechanic_user), {"role": "ADMIN"}, format="json")

    assert response.status_code == 403
    mechanic_user.refresh_from_db()
    assert mechanic_user.role == Role.MECHANIC


# --- Desactivação / reactivação ---------------------------------------------------------


def test_deactivated_member_loses_access_immediately(
    as_role, client_for, api_client, mechanic_user
):
    mechanic_client = client_for(mechanic_user)

    response = as_role("ADMIN").post(member_url(mechanic_user, "deactivate"))

    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert mechanic_client.get(ME).status_code == 401
    assert login(api_client, mechanic_user.email).status_code == 401
    mechanic_user.refresh_from_db()
    assert mechanic_user.token_version == 1
    assert AuditLog.objects.filter(action="member.deactivated").count() == 1


def test_deactivate_twice_is_idempotent(as_role, mechanic_user):
    client = as_role("ADMIN")
    client.post(member_url(mechanic_user, "deactivate"))

    response = client.post(member_url(mechanic_user, "deactivate"))

    assert response.status_code == 200
    assert AuditLog.objects.filter(action="member.deactivated").count() == 1


def test_reactivated_member_can_log_in_again(as_role, api_client, mechanic_user):
    client = as_role("ADMIN")
    client.post(member_url(mechanic_user, "deactivate"))

    response = client.post(member_url(mechanic_user, "activate"))

    assert response.status_code == 200
    assert response.json()["is_active"] is True
    assert login(api_client, mechanic_user.email).status_code == 200
    assert AuditLog.objects.filter(action="member.activated").exists()


def test_admin_cannot_deactivate_self(as_role, admin_user):
    response = as_role("ADMIN").post(member_url(admin_user, "deactivate"))

    assert response.status_code == 409
    assert error_code(response) == "SELF_MODIFICATION"
    admin_user.refresh_from_db()
    assert admin_user.is_active


def test_admin_can_deactivate_another_admin(as_role):
    other = UserFactory(email="admin2@oficina.ao", role=Role.ADMIN)

    response = as_role("ADMIN").post(member_url(other, "deactivate"))

    assert response.status_code == 200
    other.refresh_from_db()
    assert not other.is_active


@pytest.mark.parametrize("role", ["RECEPTIONIST", "MECHANIC"])
@pytest.mark.parametrize("name", ["deactivate", "activate"])
def test_non_admin_cannot_change_member_state(as_role, admin_user, role, name):
    response = as_role(role).post(member_url(admin_user, name))

    assert response.status_code == 403
    admin_user.refresh_from_db()
    assert admin_user.is_active


# --- Último Administrador ---------------------------------------------------------------
# Pela API, quem gere a equipa é sempre um Administrador activo distinto do alvo,
# por isso a regra é verificada directamente nos services (defesa em profundidade).


@pytest.fixture
def former_admin(db):
    """Actor Administrador já desactivado: não conta como Administrador activo."""
    return UserFactory(email="antigo@oficina.ao", role=Role.ADMIN, is_active=False)


def test_last_admin_cannot_be_deactivated(admin_user, former_admin):
    with pytest.raises(DomainError) as exc:
        services.set_member_active(actor=former_admin, target=admin_user, active=False)

    assert exc.value.get_codes() == "LAST_ADMIN"
    assert exc.value.status_code == 409
    admin_user.refresh_from_db()
    assert admin_user.is_active


def test_last_admin_cannot_be_demoted(admin_user, former_admin):
    with pytest.raises(DomainError) as exc:
        services.update_member(actor=former_admin, target=admin_user, role=Role.MECHANIC)

    assert exc.value.get_codes() == "LAST_ADMIN"
    admin_user.refresh_from_db()
    assert admin_user.role == Role.ADMIN


def test_inactive_admins_do_not_count(admin_user, former_admin):
    UserFactory(email="admin2@oficina.ao", role=Role.ADMIN, is_active=False)

    with pytest.raises(DomainError) as exc:
        services.set_member_active(actor=former_admin, target=admin_user, active=False)

    assert exc.value.get_codes() == "LAST_ADMIN"


def test_admin_can_be_removed_when_another_active_admin_exists(admin_user):
    other = UserFactory(email="admin2@oficina.ao", role=Role.ADMIN)

    services.update_member(actor=other, target=admin_user, role=Role.MECHANIC)

    admin_user.refresh_from_db()
    assert admin_user.role == Role.MECHANIC


# --- Gerente ------------------------------------------------------------------------------


def test_manager_creates_staff_but_not_admins_or_managers(as_role):
    manager = as_role(Role.MANAGER)

    staff = manager.post(MEMBERS, new_member(role=Role.WAREHOUSE), format="json")
    admin = manager.post(MEMBERS, new_member(email="a@oficina.ao", role=Role.ADMIN), format="json")
    peer = manager.post(MEMBERS, new_member(email="g@oficina.ao", role=Role.MANAGER), format="json")

    assert staff.status_code == 201, staff.json()
    assert admin.status_code == 403
    assert admin.json()["error"]["code"] == "ROLE_NOT_ALLOWED"
    assert peer.status_code == 403
    assert not User.objects.filter(email__in=["a@oficina.ao", "g@oficina.ao"]).exists()


def test_manager_cannot_change_or_deactivate_an_admin(as_role, admin_user):
    manager = as_role(Role.MANAGER)

    changed = manager.patch(member_url(admin_user), {"first_name": "X"}, format="json")
    deactivated = manager.post(member_url(admin_user, "deactivate"))

    assert changed.status_code == 403
    assert deactivated.status_code == 403
    admin_user.refresh_from_db()
    assert admin_user.is_active and admin_user.first_name != "X"


def test_manager_cannot_promote_staff_to_manager(as_role, receptionist_user):
    response = as_role(Role.MANAGER).patch(
        member_url(receptionist_user), {"role": Role.MANAGER}, format="json"
    )

    assert response.status_code == 403
    receptionist_user.refresh_from_db()
    assert receptionist_user.role == Role.RECEPTIONIST
