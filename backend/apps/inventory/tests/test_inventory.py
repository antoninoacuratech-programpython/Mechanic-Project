"""Inventário (Tarefa 4.1): motor de movimentos, custo médio, contagens, permissões."""

from decimal import Decimal

import pytest
from django.db import transaction
from django.urls import reverse

from apps.accounts import services as account_services
from apps.accounts.models import Role
from apps.accounts.tests.factories import UserFactory
from apps.inventory import selectors, services
from apps.inventory.models import MovementType, StockLevel, StockMovement
from apps.tenants.tests.factories import TenantFactory
from apps.workshops.models import WorkshopAccess
from apps.workshops.tests.factories import WorkshopFactory

from .factories import PartFactory

pytestmark = pytest.mark.django_db

PARTS = reverse("inventory:part-list")
LEVELS = reverse("inventory:level-list")
MOVEMENTS = reverse("inventory:movement-list")
COUNTS = reverse("inventory:count-list")
D = Decimal


def url(kind, obj, name="detail"):
    return reverse(
        f"inventory:{kind}-{name}", kwargs={"pk": obj if isinstance(obj, str) else obj.pk}
    )


def code(response):
    return response.json()["error"]["code"]


def level(part, workshop) -> Decimal:
    return StockLevel.objects.get(part=part, workshop=workshop).quantity


def assert_consistent(part, workshop):
    """ADR-0012: a soma dos movimentos tem de igualar a cache."""
    assert selectors.movements_balance(part.id, workshop.id) == level(part, workshop)


@pytest.fixture
def company():
    return TenantFactory()


@pytest.fixture
def workshops(company):
    return WorkshopFactory(tenant=company, code="TAL"), WorkshopFactory(tenant=company, code="VIA")


@pytest.fixture
def part(company):
    return PartFactory(tenant=company, name="Pastilhas dianteiras", sku="PAST-01")


@pytest.fixture
def as_role(company, client_for):
    def make(role, workshops=None):
        membership = account_services.add_membership(
            tenant=company, user=UserFactory(), role=role, all_workshops=workshops is None
        )
        for item in workshops or []:
            WorkshopAccess.objects.create(tenant=company, membership=membership, workshop=item)
        return client_for(membership.user, membership)

    return make


# --- Motor de movimentos ------------------------------------------------------------


def test_weighted_average_cost_on_entries(part, workshops):
    main, other = workshops
    with transaction.atomic():
        services.receive_stock(part=part, workshop=main, quantity=D(10), unit_cost=D(1000))
        services.receive_stock(part=part, workshop=other, quantity=D(5), unit_cost=D(1600))
    part.refresh_from_db()
    # (10 × 1000 + 5 × 1600) / 15 = 1200
    assert part.average_cost == D("1200.00")
    assert level(part, main) == D(10) and level(part, other) == D(5)
    assert_consistent(part, main)


def test_stock_never_negative_unless_allowed(company, part, workshops):
    main, _ = workshops
    with transaction.atomic():
        services.receive_stock(part=part, workshop=main, quantity=D(2), unit_cost=D(100))

    with pytest.raises(Exception) as refused:
        services.adjust_stock(part=part, workshop=main, delta=D(-3), reason="Partiu")
    assert refused.value.get_codes() == "INSUFFICIENT_STOCK"
    assert level(part, main) == D(2)

    company.settings.allow_negative_stock = True
    company.settings.save()
    part.refresh_from_db()
    services.adjust_stock(part=part, workshop=main, delta=D(-3), reason="Venda ao balcão")
    assert level(part, main) == D(-1)
    assert_consistent(part, main)


def test_transfer_creates_two_linked_movements(part, workshops):
    main, other = workshops
    with transaction.atomic():
        services.receive_stock(part=part, workshop=main, quantity=D(8), unit_cost=D(500))
    out, inbound = services.transfer_stock(part=part, source=main, target=other, quantity=D(3))

    assert out.transfer_group_id == inbound.transfer_group_id
    assert (out.movement_type, inbound.movement_type) == ("TRANSF_SAIDA", "TRANSF_ENTRADA")
    assert inbound.unit_cost == D("500.00")
    assert (level(part, main), level(part, other)) == (D(5), D(3))
    assert_consistent(part, main)
    assert_consistent(part, other)


def test_movements_are_immutable_and_corrected_by_inverse(part, workshops):
    main, _ = workshops
    with transaction.atomic():
        entry = services.receive_stock(part=part, workshop=main, quantity=D(4), unit_cost=D(300))
    with pytest.raises(RuntimeError):
        entry.reason = "x"
        entry.save()
    with pytest.raises(RuntimeError):
        entry.delete()

    inverse = services.reverse_movement(movement=entry, reason="Entrada em duplicado")
    with pytest.raises(Exception) as again:
        services.reverse_movement(movement=entry, reason="Outra vez")

    assert inverse.movement_type == MovementType.AJUSTE_NEG
    assert level(part, main) == D(0)
    assert again.value.get_codes() == "MOVEMENT_ALREADY_REVERSED"
    assert StockMovement.objects.filter(part=part).count() == 2
    assert_consistent(part, main)


def test_stock_count_generates_adjustments(company, part, workshops):
    main, _ = workshops
    other_part = PartFactory(tenant=company)
    with transaction.atomic():
        services.receive_stock(part=part, workshop=main, quantity=D(10), unit_cost=D(100))
        services.receive_stock(part=other_part, workshop=main, quantity=D(4), unit_cost=D(100))
    count = services.open_count(workshop=main)
    services.record_counts(count=count, values=[{"part": part, "counted_quantity": D(7)}])

    services.close_count(count=count)

    assert level(part, main) == D(7)  # contada: ajustada
    assert level(other_part, main) == D(4)  # não contada: igual
    assert_consistent(part, main)
    with pytest.raises(Exception) as closed:
        services.close_count(count=count)
    assert closed.value.get_codes() == "COUNT_CLOSED"


# --- API e permissões --------------------------------------------------------------


def test_manager_registers_part_and_receives_stock(as_role, workshops):
    main, _ = workshops
    client = as_role(Role.MANAGER)

    created = client.post(
        PARTS, {"sku": "oleo-5w30", "name": "Óleo 5W30", "unit": "L", "sale_price": "4500"}
    )
    duplicate = client.post(PARTS, {"sku": "OLEO-5W30", "name": "Outro"})
    received = client.post(
        url("part", created.json()["id"], "receive"),
        {"workshop": str(main.pk), "quantity": "20", "unit_cost": "3000"},
    )

    assert created.status_code == 201, created.json()
    assert created.json()["sku"] == "OLEO-5W30"
    assert code(duplicate) == "PART_SKU_EXISTS"
    assert received.json()["average_cost"] == "3000.00"
    assert received.json()["levels"][0]["quantity"] == "20.000"


def test_mechanic_reads_but_cannot_adjust(as_role, part, workshops):
    main, _ = workshops
    mechanic = as_role(Role.MECHANIC)

    assert mechanic.get(PARTS).status_code == 200
    response = mechanic.post(
        url("part", part, "adjust"), {"workshop": str(main.pk), "delta": "5", "reason": "x"}
    )
    assert response.status_code == 403


def test_adjust_requires_reason_and_accessible_workshop(as_role, part, workshops):
    main, other = workshops
    restricted = as_role(Role.MANAGER, workshops=[main])

    no_reason = restricted.post(
        url("part", part, "adjust"), {"workshop": str(main.pk), "delta": "1"}
    )
    elsewhere = restricted.post(
        url("part", part, "adjust"), {"workshop": str(other.pk), "delta": "1", "reason": "x"}
    )

    assert no_reason.status_code == 400
    assert elsewhere.status_code == 400
    assert "workshop" in elsewhere.json()["error"]["fields"]


def test_low_stock_alert_uses_workshop_minimum(as_role, company, workshops):
    main, _ = workshops
    low = PartFactory(tenant=company, min_stock=5)
    fine = PartFactory(tenant=company, min_stock=1)
    with transaction.atomic():
        services.receive_stock(part=low, workshop=main, quantity=D(2), unit_cost=D(10))
        services.receive_stock(part=fine, workshop=main, quantity=D(2), unit_cost=D(10))
    services.set_level_settings(part=fine, workshop=main, min_stock=D(3))

    ids = {
        r["part"]["id"] for r in as_role(Role.OWNER).get(LEVELS, {"low": "true"}).json()["results"]
    }

    assert ids == {str(low.pk), str(fine.pk)}


def test_movement_history_and_reverse_api(as_role, part, workshops):
    main, _ = workshops
    with transaction.atomic():
        entry = services.receive_stock(part=part, workshop=main, quantity=D(3), unit_cost=D(10))
    client = as_role(Role.OWNER)

    reversed_ = client.post(url("movement", entry, "reverse"), {"reason": "Engano"})
    history = client.get(MOVEMENTS, {"part": str(part.pk)}).json()["results"]

    assert reversed_.status_code == 200
    assert [m["movement_type"] for m in history] == ["AJUSTE_NEG", "ENTRADA"]
    assert history[1]["is_reversed"] is True


def test_only_one_open_count_per_workshop(as_role, workshops):
    main, _ = workshops
    client = as_role(Role.OWNER)

    first = client.post(COUNTS, {"workshop": str(main.pk)})
    second = client.post(COUNTS, {"workshop": str(main.pk)})

    assert first.status_code == 201
    assert code(second) == "COUNT_ALREADY_OPEN"
