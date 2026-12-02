"""Convites, gestão da equipa e acesso por oficina (Tarefa 2.5)."""

import re
from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services
from apps.accounts.models import Invitation, Role, User
from apps.core.models import AuditLog
from apps.subscriptions.models import Plan
from apps.tenants.tests.factories import TenantFactory
from apps.workshops.tests.factories import WorkshopFactory

from .factories import UserFactory

pytestmark = pytest.mark.django_db

INVITES = reverse("accounts:invitation-list")
MEMBERS = reverse("accounts:member-list")
PREVIEW = reverse("accounts:auth-invitation-preview")
ACCEPT = reverse("accounts:auth-invitation-accept")
ME = reverse("accounts:auth-me")


def member_url(membership, name="detail"):
    return reverse(f"accounts:member-{name}", kwargs={"pk": membership.pk})


@pytest.fixture
def company():
    return TenantFactory(trade_name="Auto Luanda")


@pytest.fixture
def join(company, client_for):
    """Associa um utilizador novo à empresa e devolve (cliente autenticado, membership)."""

    def make(role, tenant=None):
        membership = services.add_membership(
            tenant=tenant or company, user=UserFactory(), role=role
        )
        return client_for(membership.user, membership), membership

    return make


def invite(client, email="novo@oficina.ao", role="MECHANIC", capture=None):
    if capture is None:
        return client.post(INVITES, {"email": email, "role": role}, format="json")
    with capture(execute=True):
        return client.post(INVITES, {"email": email, "role": role}, format="json")


def token_from_email() -> str:
    match = re.search(r"accept-invite\?token=([\w-]+)", mail.outbox[-1].body)
    assert match
    return match.group(1)


# --- Convites -------------------------------------------------------------------------


def test_owner_invites_and_new_user_accepts(join, django_capture_on_commit_callbacks, api_client):
    owner_client, _ = join(Role.OWNER)

    created = invite(owner_client, capture=django_capture_on_commit_callbacks)
    token = token_from_email()
    preview = api_client.get(PREVIEW, {"token": token})
    accepted = api_client.post(
        ACCEPT,
        {"token": token, "password": "Mecanico-Novo-2026", "first_name": "Rui", "client": "mobile"},
        format="json",
    )

    assert created.status_code == 201
    assert created.json()["status"] == "PENDENTE"
    assert "Auto Luanda" in mail.outbox[0].subject
    assert preview.json() == {
        "company": "Auto Luanda",
        "email": "novo@oficina.ao",
        "role": "MECHANIC",
        "role_label": "Mecânico",
        "has_account": False,
    }
    assert accepted.status_code == 200
    session = accepted.json()["session"]
    assert session["active_membership"]["role"] == "MECHANIC"
    assert session["user"]["first_name"] == "Rui"
    assert Invitation.objects.get().status == "ACEITE"
    assert AuditLog.objects.filter(action__startswith="invitation.").count() == 2


def test_invitation_token_is_single_use(join, django_capture_on_commit_callbacks, api_client):
    owner_client, _ = join(Role.OWNER)
    invite(owner_client, capture=django_capture_on_commit_callbacks)
    token = token_from_email()
    payload = {"token": token, "password": "Mecanico-Novo-2026"}

    api_client.post(ACCEPT, payload, format="json")
    again = api_client.post(ACCEPT, payload, format="json")

    assert again.status_code == 400
    assert again.json()["error"]["code"] == "INVITATION_INVALID"


def test_token_is_stored_only_as_hash(join, django_capture_on_commit_callbacks):
    owner_client, _ = join(Role.OWNER)
    invite(owner_client, capture=django_capture_on_commit_callbacks)

    assert Invitation.objects.get().token_hash != token_from_email()
    assert len(Invitation.objects.get().token_hash) == 64


def test_existing_account_must_prove_password(join, django_capture_on_commit_callbacks, api_client):
    owner_client, _ = join(Role.OWNER)
    UserFactory(email="cliente@oficina.ao")  # conta já existente (ex.: cliente noutra empresa)
    invite(owner_client, email="cliente@oficina.ao", capture=django_capture_on_commit_callbacks)
    token = token_from_email()

    wrong = api_client.post(ACCEPT, {"token": token, "password": "adivinhada"}, format="json")
    right = api_client.post(
        ACCEPT, {"token": token, "password": "palavra-passe-de-teste"}, format="json"
    )

    assert wrong.status_code == 401
    assert right.status_code == 200


def test_expired_and_revoked_invitations_cannot_be_accepted(
    join, django_capture_on_commit_callbacks, api_client
):
    owner_client, _ = join(Role.OWNER)
    created = invite(owner_client, capture=django_capture_on_commit_callbacks).json()
    token = token_from_email()
    Invitation.objects.filter(pk=created["id"]).update(expires_at=timezone.now() - timedelta(1))

    expired = api_client.post(
        ACCEPT, {"token": token, "password": "X-Senha-2026-ok"}, format="json"
    )
    revoke = owner_client.post(reverse("accounts:invitation-revoke", kwargs={"pk": created["id"]}))

    assert expired.json()["error"]["code"] == "INVITATION_INVALID"
    assert revoke.status_code == 409  # já não está pendente (expirou)


def test_new_invitation_replaces_pending_one(join):
    owner_client, _ = join(Role.OWNER)

    invite(owner_client, role="MECHANIC")
    invite(owner_client, role="RECEPTIONIST")

    statuses = sorted(i.status for i in Invitation.objects.all())
    assert statuses == ["PENDENTE", "REVOGADO"]


@pytest.mark.parametrize(
    ("inviter", "role", "allowed"),
    [
        (Role.OWNER, "OWNER", True),
        (Role.ADMIN, "OWNER", False),
        (Role.ADMIN, "ADMIN", False),
        (Role.ADMIN, "MANAGER", True),
    ],
)
def test_role_hierarchy_on_invitations(join, inviter, role, allowed):
    client, _ = join(inviter)

    response = invite(client, role=role)

    assert response.status_code == (201 if allowed else 403)
    if not allowed:
        assert response.json()["error"]["code"] == "ROLE_NOT_ALLOWED"


@pytest.mark.parametrize("role", [Role.MANAGER, Role.RECEPTIONIST, Role.MECHANIC])
def test_non_admin_cannot_invite(join, role):
    client, _ = join(role)

    assert invite(client).status_code == 403


def test_cannot_invite_existing_member(join):
    owner_client, mechanic = join(Role.OWNER)[0], join(Role.MECHANIC)[1]

    response = invite(owner_client, email=mechanic.user.email)

    assert response.json()["error"]["code"] == "ALREADY_MEMBER"


def test_invitation_respects_plan_user_limit(client_for):
    plan = Plan.objects.create(code="solo", name="Solo", monthly_price=0, max_users=1)
    tenant = TenantFactory(plan=plan)
    owner = services.add_membership(tenant=tenant, user=UserFactory(), role=Role.OWNER)

    response = invite(client_for(owner.user, owner))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "PLAN_LIMIT_REACHED"


# --- Gestão da equipa ----------------------------------------------------------------


def test_list_team_excludes_customers(join, company):
    owner_client, _ = join(Role.OWNER)
    join(Role.MECHANIC)
    services.add_membership(tenant=company, user=UserFactory(), role=Role.CUSTOMER)

    roles = sorted(m["role"] for m in owner_client.get(MEMBERS).json()["results"])

    assert roles == ["MECHANIC", "OWNER"]


def test_change_role_is_audited(join):
    owner_client, _ = join(Role.OWNER)
    _, mechanic = join(Role.MECHANIC)

    response = owner_client.patch(member_url(mechanic), {"role": "WORKSHOP_CHIEF"}, format="json")

    assert response.status_code == 200
    entry = AuditLog.objects.get(action="member.changed")
    assert entry.changes == {"role": {"from": "MECHANIC", "to": "WORKSHOP_CHIEF"}}


def test_last_owner_cannot_be_demoted(join):
    owner_client, owner = join(Role.OWNER)
    # O próprio Proprietário tenta despromover-se, sendo o único.
    response = owner_client.patch(member_url(owner), {"role": "ADMIN"}, format="json")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "LAST_OWNER"


def test_admin_cannot_manage_owner(join):
    admin_client, _ = join(Role.ADMIN)
    _, owner = join(Role.OWNER)

    response = admin_client.post(member_url(owner, "deactivate"))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ROLE_NOT_ALLOWED"


def test_cannot_deactivate_self(join):
    owner_client, owner = join(Role.OWNER)

    response = owner_client.post(member_url(owner, "deactivate"))

    assert response.json()["error"]["code"] == "SELF_MODIFICATION"


def test_deactivated_member_loses_access_immediately(join):
    owner_client, _ = join(Role.OWNER)
    mechanic_client, mechanic = join(Role.MECHANIC)

    owner_client.post(member_url(mechanic, "deactivate"))
    response = mechanic_client.get(ME)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "MEMBERSHIP_REVOKED"
    assert AuditLog.objects.filter(action="member.deactivated").exists()


# --- Acesso por oficina ---------------------------------------------------------------


def test_assign_workshops_to_member(join, company):
    owner_client, _ = join(Role.OWNER)
    mechanic_client, mechanic = join(Role.MECHANIC)
    viana = WorkshopFactory(tenant=company, name="Viana")
    WorkshopFactory(tenant=company, name="Cacuaco")
    url = reverse("workshops:member-workshops", kwargs={"membership_id": mechanic.pk})

    response = owner_client.put(url, {"workshops": [str(viana.pk)]}, format="json")
    visible = mechanic_client.get(reverse("workshops:workshop-list")).json()["results"]

    assert response.status_code == 200
    assert [w["name"] for w in visible] == ["Viana"]
    assert AuditLog.objects.filter(action="member.workshops_changed").exists()


def test_cannot_assign_other_company_workshop(join):
    owner_client, _ = join(Role.OWNER)
    _, mechanic = join(Role.MECHANIC)
    foreign = WorkshopFactory(tenant=TenantFactory())
    url = reverse("workshops:member-workshops", kwargs={"membership_id": mechanic.pk})

    response = owner_client.put(url, {"workshops": [str(foreign.pk)]}, format="json")

    assert response.status_code == 400
    assert "workshops" in response.json()["error"]["fields"]


def test_cannot_touch_other_company_member(join):
    owner_client, _ = join(Role.OWNER)
    other_company = TenantFactory()
    foreign = services.add_membership(tenant=other_company, user=UserFactory(), role=Role.MECHANIC)
    url = reverse("workshops:member-workshops", kwargs={"membership_id": foreign.pk})

    assert owner_client.put(url, {"workshops": []}, format="json").status_code == 404
    assert owner_client.get(url).status_code == 404


def test_platform_actions_are_audited(client_for):
    admin = User.objects.create_superuser(email="root@mecanicapro.ao", password="x" * 12)
    tenant = TenantFactory()

    client_for(admin).post(reverse("platform:tenant-suspend", kwargs={"pk": tenant.pk}))

    entry = AuditLog.objects.get(action="platform.tenant.suspend")
    assert entry.actor_email == "root@mecanicapro.ao"
    assert entry.tenant_id == tenant.pk


# --- Convite do primeiro Proprietário (Super Administrador) ------------------------


def owner_invite_url(tenant):
    return reverse("accounts:platform-invite-owner", kwargs={"tenant_id": tenant.pk})


def test_platform_admin_invites_first_owner_who_can_then_log_in(
    client_for, api_client, django_capture_on_commit_callbacks
):
    admin = User.objects.create_superuser(email="root@mecanicapro.ao", password="x" * 12)
    tenant = TenantFactory(trade_name="Auto Nova")

    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(admin).post(
            owner_invite_url(tenant), {"email": "dono@autonova.ao"}, format="json"
        )
    accepted = api_client.post(
        ACCEPT, {"token": token_from_email(), "password": "Dono-Auto-Nova-2026"}, format="json"
    )

    assert response.status_code == 201
    assert response.json()["role"] == "OWNER"
    session = accepted.json()["session"]
    assert session["active_membership"]["role"] == "OWNER"
    assert session["active_membership"]["tenant"]["trade_name"] == "Auto Nova"
    assert "workshops.manage" in session["permissions"]


def test_dev_invite_link_only_with_debug(client_for, settings):
    admin = User.objects.create_superuser(email="root@mecanicapro.ao", password="x" * 12)
    client = client_for(admin)

    settings.DEBUG = False
    hidden = client.post(owner_invite_url(TenantFactory()), {"email": "a@x.ao"}, format="json")
    settings.DEBUG = True
    shown = client.post(owner_invite_url(TenantFactory()), {"email": "b@x.ao"}, format="json")

    assert hidden.json()["dev_invite_link"] is None
    assert "/accept-invite?token=" in shown.json()["dev_invite_link"]


@pytest.mark.parametrize("role", [Role.OWNER, Role.ADMIN])
def test_company_users_cannot_invite_owner_of_another_company(join, role):
    client, _ = join(role)

    response = client.post(owner_invite_url(TenantFactory()), {"email": "x@x.ao"}, format="json")

    assert response.status_code == 403
