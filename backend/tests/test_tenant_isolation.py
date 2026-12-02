"""Suite transversal de isolamento entre empresas (06_SECURITY.md, T10; RNF-01).

Descobre automaticamente TODOS os endpoints baseados em `TenantScopedViewSet`
registados nas rotas e, para cada um, prova que um utilizador da empresa A:
- não vê dados da empresa B nas listagens;
- recebe 404 ao ler, editar ou executar acções sobre objectos da empresa B;
- não consegue criar registos noutra empresa enviando `tenant` no corpo.

Um endpoint novo sem caso registado em CASES faz falhar
`test_every_scoped_endpoint_has_an_isolation_case`: ninguém pode
acrescentar dados de empresa sem provar o isolamento.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta

import pytest
from django.urls import URLPattern, URLResolver, get_resolver, reverse
from django.utils import timezone

from apps.accounts import services as account_services
from apps.accounts.models import Invitation, Membership, Role, User
from apps.accounts.tests.factories import UserFactory
from apps.accounts.viewsets import TenantScopedViewSet
from apps.appointments.models import Appointment
from apps.appointments.tests.factories import AppointmentFactory
from apps.customers.models import Customer, CustomerContact
from apps.customers.tests.factories import CustomerContactFactory, CustomerFactory
from apps.diagnostics.models import Diagnostic, DiagnosticPhoto, InspectionTemplate
from apps.diagnostics.tests.factories import DiagnosticFactory, DiagnosticPhotoFactory
from apps.inventory.models import Part, PartCategory, StockCount, StockLevel, StockMovement, Tool
from apps.inventory.tests.factories import (
    PartCategoryFactory,
    PartFactory,
    StockCountFactory,
    StockLevelFactory,
    ToolFactory,
)
from apps.mechanics.models import Absence, Mechanic, Specialty
from apps.mechanics.tests.factories import AbsenceFactory, MechanicFactory
from apps.service_orders.models import (
    Quote,
    ServiceCatalogItem,
    ServiceCategory,
    ServiceOrder,
    ServiceOrderTask,
)
from apps.service_orders.tests.factories import (
    CatalogItemFactory,
    QuoteFactory,
    ServiceCategoryFactory,
    ServiceOrderFactory,
    TaskFactory,
)
from apps.tenants.models import Tenant
from apps.tenants.tests.factories import TenantFactory
from apps.vehicles.models import Vehicle
from apps.vehicles.tests.factories import VehicleFactory
from apps.workshops.models import Workshop
from apps.workshops.tests.factories import WorkshopFactory


@dataclass(frozen=True)
class IsolationCase:
    namespace: str
    basename: str
    model: type
    make: Callable[[Tenant], object]
    # Dicionário fixo, ou função que recebe a empresa A (para referir objectos dela).
    create_payload: dict | Callable[[Tenant], dict] | None = None
    update_payload: dict | None = None
    extra: dict = field(default_factory=dict)

    def url(self, name: str, **kwargs) -> str:
        return reverse(f"{self.namespace}:{self.basename}-{name}", kwargs=kwargs or None)


def _appointment_payload(tenant: Tenant) -> dict:
    workshop = WorkshopFactory(tenant=tenant)
    vehicle = VehicleFactory(tenant=tenant)
    return {
        "workshop": str(workshop.pk),
        "customer": str(vehicle.customer_id),
        "vehicle": str(vehicle.pk),
        "service": "Revisão",
        "start_at": "2026-12-10T08:00:00Z",
        "end_at": "2026-12-10T09:00:00Z",
    }


def _diagnostic_payload(tenant: Tenant) -> dict:
    workshop = WorkshopFactory(tenant=tenant)
    vehicle = VehicleFactory(tenant=tenant)
    return {
        "workshop": str(workshop.pk),
        "customer": str(vehicle.customer_id),
        "vehicle": str(vehicle.pk),
        "mileage_in": vehicle.current_mileage + 100,
        "customer_complaint": "Revisão",
    }


def _parties_payload(tenant: Tenant) -> dict:
    workshop = WorkshopFactory(tenant=tenant)
    vehicle = VehicleFactory(tenant=tenant)
    return {
        "workshop": str(workshop.pk),
        "customer": str(vehicle.customer_id),
        "vehicle": str(vehicle.pk),
    }


def _movement(tenant: Tenant):
    from decimal import Decimal

    from django.db import transaction

    from apps.inventory.services import receive_stock

    with transaction.atomic():
        return receive_stock(
            part=PartFactory(tenant=tenant),
            workshop=WorkshopFactory(tenant=tenant),
            quantity=Decimal(1),
            unit_cost=Decimal(10),
        )


# Um caso por endpoint com dados de empresa. Acrescentar aqui ao criar endpoints.
CASES: dict[str, IsolationCase] = {
    "workshop": IsolationCase(
        namespace="workshops",
        basename="workshop",
        model=Workshop,
        make=lambda tenant: WorkshopFactory(tenant=tenant),
        create_payload={"name": "Filial Nova", "code": "NOVA"},
        update_payload={"name": "Nome alterado"},
    ),
    "member": IsolationCase(
        namespace="accounts",
        basename="member",
        model=Membership,
        make=lambda tenant: account_services.add_membership(
            tenant=tenant, user=UserFactory(), role=Role.MECHANIC
        ),
        update_payload={"all_workshops": True},
    ),
    "invitation": IsolationCase(
        namespace="accounts",
        basename="invitation",
        model=Invitation,
        make=lambda tenant: Invitation.objects.create(
            tenant=tenant,
            email=f"convite-{uuid.uuid4().hex[:8]}@exemplo.ao",
            role=Role.MECHANIC,
            token_hash=uuid.uuid4().hex * 2,
            expires_at=timezone.now() + timedelta(days=3),
        ),
        create_payload={"email": "novo.mecanico@exemplo.ao", "role": "MECHANIC"},
    ),
    "customer": IsolationCase(
        namespace="customers",
        basename="customer",
        model=Customer,
        make=lambda tenant: CustomerFactory(tenant=tenant),
        create_payload={"name": "Cliente Novo", "phone": "923000111"},
        update_payload={"name": "Nome alterado"},
    ),
    "contact": IsolationCase(
        namespace="customers",
        basename="contact",
        model=CustomerContact,
        make=lambda tenant: CustomerContactFactory(tenant=tenant),
        create_payload=lambda tenant: {
            "customer": str(CustomerFactory(tenant=tenant).pk),
            "name": "Gestor de frota",
        },
        update_payload={"name": "Outro nome"},
    ),
    "vehicle": IsolationCase(
        namespace="vehicles",
        basename="vehicle",
        model=Vehicle,
        make=lambda tenant: VehicleFactory(tenant=tenant),
        create_payload=lambda tenant: {
            "customer": str(CustomerFactory(tenant=tenant).pk),
            "plate": "LD-99-88-ZZ",
            "make": "Hyundai",
        },
        update_payload={"color": "Vermelho"},
    ),
    "mechanic": IsolationCase(
        namespace="mechanics",
        basename="mechanic",
        model=Mechanic,
        make=lambda tenant: MechanicFactory(tenant=tenant),
        create_payload=lambda tenant: {
            "workshop": str(WorkshopFactory(tenant=tenant).pk),
            "full_name": "Mecânico Novo",
        },
        update_payload={"full_name": "Nome alterado"},
    ),
    "absence": IsolationCase(
        namespace="mechanics",
        basename="absence",
        model=Absence,
        make=lambda tenant: AbsenceFactory(tenant=tenant),
        create_payload=lambda tenant: {
            "mechanic": str(MechanicFactory(tenant=tenant).pk),
            "start_at": "2026-12-10T08:00:00Z",
            "end_at": "2026-12-10T12:00:00Z",
        },
    ),
    "appointment": IsolationCase(
        namespace="appointments",
        basename="appointment",
        model=Appointment,
        make=lambda tenant: AppointmentFactory(tenant=tenant),
        create_payload=lambda tenant: _appointment_payload(tenant),
        update_payload={"notes": "Alterado"},
    ),
    "diagnostic": IsolationCase(
        namespace="diagnostics",
        basename="diagnostic",
        model=Diagnostic,
        make=lambda tenant: DiagnosticFactory(tenant=tenant),
        create_payload=lambda tenant: _diagnostic_payload(tenant),
        update_payload={"recommendations": "Alterado"},
    ),
    "photo": IsolationCase(
        namespace="diagnostics",
        basename="photo",
        model=DiagnosticPhoto,
        make=lambda tenant: DiagnosticPhotoFactory(tenant=tenant),
    ),
    "template": IsolationCase(
        namespace="diagnostics",
        basename="template",
        model=InspectionTemplate,
        make=lambda tenant: InspectionTemplate.objects.create(tenant=tenant, name="Checklist"),
        create_payload={"name": "Nova", "items": [{"group": "Motor", "label": "Óleo"}]},
        update_payload={"name": "Outro nome"},
    ),
    "category": IsolationCase(
        namespace="service_orders",
        basename="category",
        model=ServiceCategory,
        make=lambda tenant: ServiceCategoryFactory(tenant=tenant),
        create_payload={"name": "Motor"},
        update_payload={"name": "Outro nome"},
    ),
    "catalog-item": IsolationCase(
        namespace="service_orders",
        basename="catalog-item",
        model=ServiceCatalogItem,
        make=lambda tenant: CatalogItemFactory(tenant=tenant),
        create_payload={"name": "Mudança de óleo", "default_price": "12500.00"},
        update_payload={"name": "Outro nome"},
    ),
    "quote": IsolationCase(
        namespace="service_orders",
        basename="quote",
        model=Quote,
        make=lambda tenant: QuoteFactory(tenant=tenant),
        create_payload=lambda tenant: _parties_payload(tenant),
        update_payload={"notes": "Alterado"},
    ),
    "order": IsolationCase(
        namespace="service_orders",
        basename="order",
        model=ServiceOrder,
        make=lambda tenant: ServiceOrderFactory(tenant=tenant),
        create_payload=lambda tenant: {**_parties_payload(tenant), "mileage_in": 999_999},
        update_payload={"internal_notes": "Alterado"},
    ),
    "task": IsolationCase(
        namespace="service_orders",
        basename="task",
        model=ServiceOrderTask,
        make=lambda tenant: TaskFactory(tenant=tenant),
        update_payload={"title": "Outro título"},
    ),
    "part-category": IsolationCase(
        namespace="inventory",
        basename="part-category",
        model=PartCategory,
        make=lambda tenant: PartCategoryFactory(tenant=tenant),
        create_payload={"name": "Travões"},
        update_payload={"name": "Outro nome"},
    ),
    "part": IsolationCase(
        namespace="inventory",
        basename="part",
        model=Part,
        make=lambda tenant: PartFactory(tenant=tenant),
        create_payload={"sku": "ISO-1", "name": "Filtro"},
        update_payload={"name": "Outro nome"},
    ),
    "level": IsolationCase(
        namespace="inventory",
        basename="level",
        model=StockLevel,
        make=lambda tenant: StockLevelFactory(tenant=tenant),
    ),
    "movement": IsolationCase(
        namespace="inventory",
        basename="movement",
        model=StockMovement,
        make=lambda tenant: _movement(tenant),
    ),
    "count": IsolationCase(
        namespace="inventory",
        basename="count",
        model=StockCount,
        make=lambda tenant: StockCountFactory(tenant=tenant),
        create_payload=lambda tenant: {"workshop": str(WorkshopFactory(tenant=tenant).pk)},
    ),
    "tool": IsolationCase(
        namespace="inventory",
        basename="tool",
        model=Tool,
        make=lambda tenant: ToolFactory(tenant=tenant),
        create_payload=lambda tenant: {
            "workshop": str(WorkshopFactory(tenant=tenant).pk),
            "code": "ISO-T",
            "name": "Macaco",
        },
        update_payload={"name": "Outro nome"},
    ),
    "specialty": IsolationCase(
        namespace="mechanics",
        basename="specialty",
        model=Specialty,
        make=lambda tenant: Specialty.objects.create(
            tenant=tenant, name=f"Especialidade {uuid.uuid4().hex[:6]}"
        ),
        create_payload={"name": "Especialidade nova"},
        update_payload={"name": "Outro nome"},
    ),
}


def _iter_patterns(patterns, namespace=""):
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            ns = pattern.namespace or namespace
            yield from _iter_patterns(pattern.url_patterns, ns)
        elif isinstance(pattern, URLPattern):
            yield namespace, pattern


def _scoped_viewsets() -> dict[str, type]:
    found = {}
    for _, pattern in _iter_patterns(get_resolver().url_patterns):
        cls = getattr(pattern.callback, "cls", None)
        if cls is not None and issubclass(cls, TenantScopedViewSet):
            found[pattern.callback.initkwargs["basename"]] = cls
    return found


def test_every_scoped_endpoint_has_an_isolation_case():
    discovered = set(_scoped_viewsets())

    assert discovered, "Nenhum endpoint de empresa encontrado — a descoberta falhou."
    missing = discovered - set(CASES)
    assert not missing, f"Endpoints sem caso de isolamento em CASES: {sorted(missing)}"


# --- Cenário: dono da empresa A, dados nas empresas A e B ------------------------


@pytest.fixture
def world(db, client_for):
    tenant_a, tenant_b = (
        TenantFactory(trade_name="Empresa A"),
        TenantFactory(trade_name="Empresa B"),
    )
    owner_a = User.objects.create_user(email="dono@empresa-a.ao")
    membership_a = account_services.add_membership(tenant=tenant_a, user=owner_a, role=Role.OWNER)
    return {
        "tenant_a": tenant_a,
        "tenant_b": tenant_b,
        "client": client_for(owner_a, membership_a),
    }


CASE_PARAMS = [pytest.param(case, id=name) for name, case in CASES.items()]


@pytest.mark.parametrize("case", CASE_PARAMS)
def test_list_never_shows_other_company_data(world, case):
    own = case.make(world["tenant_a"])
    foreign = case.make(world["tenant_b"])

    response = world["client"].get(case.url("list"))

    assert response.status_code == 200
    ids = {item["id"] for item in response.json()["results"]}
    assert str(own.pk) in ids
    assert str(foreign.pk) not in ids


@pytest.mark.parametrize("case", CASE_PARAMS)
def test_retrieve_other_company_object_is_404(world, case):
    foreign = case.make(world["tenant_b"])

    response = world["client"].get(case.url("detail", pk=foreign.pk))

    assert response.status_code == 404


@pytest.mark.parametrize("case", CASE_PARAMS)
def test_update_other_company_object_is_404_and_unchanged(world, case):
    if case.update_payload is None:
        pytest.skip("Endpoint sem edição.")
    foreign = case.make(world["tenant_b"])
    before = case.model.objects.values().get(pk=foreign.pk)

    response = world["client"].patch(
        case.url("detail", pk=foreign.pk), case.update_payload, format="json"
    )

    assert response.status_code == 404
    assert case.model.objects.values().get(pk=foreign.pk) == before


@pytest.mark.parametrize("case", CASE_PARAMS)
def test_update_other_company_object_with_invalid_body_is_still_404(world, case):
    """Validar o corpo antes de resolver o objecto devolveria 400 e revelaria que existe."""
    if case.update_payload is None:
        pytest.skip("Endpoint sem edição.")
    foreign = case.make(world["tenant_b"])
    invalid = {key: [{"invalido": True}] for key in case.update_payload}

    response = world["client"].patch(case.url("detail", pk=foreign.pk), invalid, format="json")

    assert response.status_code == 404


@pytest.mark.parametrize("case", CASE_PARAMS)
def test_detail_actions_on_other_company_object_are_404(world, case):
    viewset = _scoped_viewsets()[case.basename]
    detail_actions = [a for a in viewset.get_extra_actions() if a.detail]
    foreign = case.make(world["tenant_b"])
    before = case.model.objects.values().get(pk=foreign.pk)

    for extra in detail_actions:
        method = next(iter(extra.mapping))  # ex.: "post"
        url = case.url(extra.url_name, pk=foreign.pk)
        response = getattr(world["client"], method)(url, {}, format="json")
        assert response.status_code == 404, f"{extra.url_name}: {response.status_code}"

    assert case.model.objects.values().get(pk=foreign.pk) == before


@pytest.mark.parametrize("case", CASE_PARAMS)
def test_create_ignores_tenant_sent_by_client(world, case):
    if case.create_payload is None:
        pytest.skip("Endpoint sem criação.")
    base = case.create_payload
    base = base(world["tenant_a"]) if callable(base) else base
    payload = {**base, "tenant": str(world["tenant_b"].pk)}

    response = world["client"].post(case.url("list"), payload, format="json")

    assert response.status_code == 201, response.json()
    created = case.model.objects.get(pk=response.json()["id"])
    assert created.tenant_id == world["tenant_a"].pk


@pytest.mark.parametrize("case", CASE_PARAMS)
def test_without_active_company_access_is_refused(db, client_for, case):
    admin = User.objects.create_superuser(email="root@mecanicapro.ao", password="x" * 12)

    response = client_for(admin).get(case.url("list"))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "TENANT_REQUIRED"
