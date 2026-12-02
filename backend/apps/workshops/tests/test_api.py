import pytest
from django.urls import reverse
from rest_framework import serializers

from apps.accounts import services as account_services
from apps.accounts.models import Role
from apps.accounts.tests.factories import UserFactory
from apps.core.exceptions import DomainError
from apps.core.fields import TenantScopedRelatedField
from apps.tenants.tests.factories import TenantFactory
from apps.workshops import services
from apps.workshops.models import Workshop

from .factories import WorkshopFactory

pytestmark = pytest.mark.django_db

LIST = reverse("workshops:workshop-list")


def detail(workshop):
    return reverse("workshops:workshop-detail", kwargs={"pk": workshop.pk})


def action(workshop, name):
    return reverse(f"workshops:workshop-{name}", kwargs={"pk": workshop.pk})


@pytest.fixture
def company():
    return TenantFactory(trade_name="Auto Luanda")


@pytest.fixture
def member(company, client_for):
    """Cria utilizador com o perfil pedido na empresa e devolve (cliente, membership)."""

    def make(role):
        membership = account_services.add_membership(tenant=company, user=UserFactory(), role=role)
        return client_for(membership.user, membership), membership

    return make


# --- Criação e regras de negócio -------------------------------------------------


def test_owner_creates_first_workshop_as_headquarters(member):
    client, _ = member(Role.OWNER)

    response = client.post(LIST, {"name": "Sede Talatona", "code": "tlt"}, format="json")

    assert response.status_code == 201
    body = response.json()
    assert body["code"] == "TLT"
    assert body["is_headquarters"] is True
    assert "tenant" not in body


def test_duplicate_code_in_same_company_is_409(member, company):
    WorkshopFactory(tenant=company, code="LDA")
    client, _ = member(Role.OWNER)

    response = client.post(LIST, {"name": "Outra", "code": "lda"}, format="json")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "WORKSHOP_CODE_EXISTS"


def test_same_code_allowed_in_different_companies(member):
    WorkshopFactory(tenant=TenantFactory(), code="LDA")
    client, _ = member(Role.OWNER)

    assert client.post(LIST, {"name": "Luanda", "code": "LDA"}, format="json").status_code == 201


@pytest.mark.parametrize("code", ["L", "COM ESPACO", "MUITOLONGO123", "lda-1"])
def test_invalid_code_is_400(member, code):
    client, _ = member(Role.OWNER)

    response = client.post(LIST, {"name": "X", "code": code}, format="json")

    assert response.status_code == 400
    assert "code" in response.json()["error"]["fields"]


def test_new_headquarters_replaces_previous(member, company):
    old = WorkshopFactory(tenant=company, is_headquarters=True)
    new = WorkshopFactory(tenant=company)
    client, _ = member(Role.ADMIN)

    response = client.patch(detail(new), {"is_headquarters": True}, format="json")

    assert response.status_code == 200
    old.refresh_from_db()
    assert old.is_headquarters is False
    assert Workshop.objects.filter(tenant=company, is_headquarters=True).count() == 1


def test_headquarters_cannot_be_deactivated(member, company):
    hq = WorkshopFactory(tenant=company, is_headquarters=True)
    client, _ = member(Role.OWNER)

    response = client.post(action(hq, "deactivate"))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "HEADQUARTERS_CANNOT_BE_DEACTIVATED"


def test_deactivate_and_reactivate_branch(member, company):
    branch = WorkshopFactory(tenant=company)
    client, _ = member(Role.OWNER)

    assert client.post(action(branch, "deactivate")).json()["is_active"] is False
    assert client.post(action(branch, "activate")).json()["is_active"] is True


def test_delete_is_not_available(member, company):
    client, _ = member(Role.OWNER)

    assert client.delete(detail(WorkshopFactory(tenant=company))).status_code == 405


# --- Permissões (RBAC) -------------------------------------------------------------


@pytest.mark.parametrize(
    "role",
    [Role.MANAGER, Role.RECEPTIONIST, Role.WORKSHOP_CHIEF, Role.MECHANIC, Role.FINANCE],
)
def test_non_admin_staff_cannot_create_or_edit(member, company, role):
    workshop = WorkshopFactory(tenant=company)
    client, _ = member(role)

    create = client.post(LIST, {"name": "X", "code": "XX"}, format="json")
    edit = client.patch(detail(workshop), {"name": "Y"}, format="json")

    assert create.status_code == 403
    assert create.json()["error"]["code"] == "PERMISSION_DENIED"
    # Sem acesso à oficina, o objecto "não existe" para este perfil (404);
    # com acesso, a falta de permissão dá 403. Ambos impedem a edição.
    assert edit.status_code in (403, 404)
    workshop.refresh_from_db()
    assert workshop.name != "Y"


def test_customer_cannot_list_workshops(member):
    client, _ = member(Role.CUSTOMER)

    assert client.get(LIST).status_code == 403


# --- Âmbito por oficina ----------------------------------------------------------


def test_workshop_scoped_role_sees_only_assigned_workshops(member, company):
    assigned = WorkshopFactory(tenant=company, name="Viana")
    other = WorkshopFactory(tenant=company, name="Cacuaco")
    client, membership = member(Role.MECHANIC)
    services.set_workshop_access(membership=membership, workshops=[assigned])

    names = {w["name"] for w in client.get(LIST).json()["results"]}

    assert names == {"Viana"}
    assert client.get(detail(other)).status_code == 404
    assert client.get(detail(assigned)).status_code == 200


def test_company_wide_role_sees_all_workshops(member, company):
    WorkshopFactory(tenant=company)
    WorkshopFactory(tenant=company)
    client, _ = member(Role.OWNER)

    assert client.get(LIST).json()["count"] == 2


def test_access_to_other_company_workshop_is_rejected(company):
    membership = account_services.add_membership(
        tenant=company, user=UserFactory(), role=Role.MECHANIC
    )
    foreign = WorkshopFactory(tenant=TenantFactory())

    with pytest.raises(DomainError) as exc:
        services.set_workshop_access(membership=membership, workshops=[foreign])

    assert exc.value.get_codes() == "CROSS_TENANT_REFERENCE"


# --- Listagem: pesquisa, paginação, desempenho ------------------------------------


def test_search_and_pagination(member, company):
    for i in range(3):
        WorkshopFactory(tenant=company, name=f"Talatona {i}")
    WorkshopFactory(tenant=company, name="Viana")
    client, _ = member(Role.OWNER)

    body = client.get(LIST, {"search": "talatona", "page_size": 2}).json()

    assert body["count"] == 3
    assert len(body["results"]) == 2
    assert body["next"]


def test_list_query_count_does_not_grow_with_rows(member, company, django_assert_max_num_queries):
    client, _ = member(Role.OWNER)
    WorkshopFactory(tenant=company)
    with django_assert_max_num_queries(8) as small:
        client.get(LIST)
    for _ in range(10):
        WorkshopFactory(tenant=company)

    with django_assert_max_num_queries(len(small.captured_queries)):
        client.get(LIST)


# --- /auth/me e permissões efectivas ----------------------------------------------


def test_me_lists_effective_permissions(member):
    owner_client, _ = member(Role.OWNER)
    reception_client, _ = member(Role.RECEPTIONIST)
    me = reverse("accounts:auth-me")

    owner_perms = owner_client.get(me).json()["permissions"]
    reception_perms = reception_client.get(me).json()["permissions"]

    assert "workshops.manage" in owner_perms
    assert "workshops.view" in reception_perms
    assert "workshops.manage" not in reception_perms


# --- TenantScopedRelatedField (T5) ---------------------------------------------------


class _Input(serializers.Serializer):
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all())


class _FakeRequest:
    def __init__(self, tenant):
        self.tenant = tenant


def test_related_field_accepts_own_and_rejects_foreign_workshop(company):
    own = WorkshopFactory(tenant=company)
    foreign = WorkshopFactory(tenant=TenantFactory())
    context = {"request": _FakeRequest(company)}

    ok = _Input(data={"workshop": str(own.pk)}, context=context)
    bad = _Input(data={"workshop": str(foreign.pk)}, context=context)

    assert ok.is_valid(), ok.errors
    assert ok.validated_data["workshop"] == own
    assert not bad.is_valid()
    assert str(bad.errors["workshop"][0]) == "Registo não encontrado."


def test_related_field_rejects_everything_without_active_company(company):
    own = WorkshopFactory(tenant=company)

    serializer = _Input(data={"workshop": str(own.pk)}, context={"request": _FakeRequest(None)})

    assert not serializer.is_valid()
