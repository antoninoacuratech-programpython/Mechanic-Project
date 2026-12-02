"""Inventário (Tarefa 4.1): motor de movimentos, custo médio, contagens, permissões."""

from decimal import Decimal

import pytest
from django.db import transaction
from django.urls import reverse

from apps.core.models import Oficina
from apps.inventory import selectors, services
from apps.inventory.models import MovementType, Part, StockMovement

from .factories import PartFactory

pytestmark = pytest.mark.django_db

PARTS = reverse("inventory:part-list")
MOVEMENTS = reverse("inventory:movement-list")
COUNTS = reverse("inventory:count-list")
D = Decimal


def url(kind, obj, name="detail"):
    return reverse(
        f"inventory:{kind}-{name}", kwargs={"pk": obj if isinstance(obj, str) else obj.pk}
    )


def code(response):
    return response.json()["error"]["code"]


def stock(part) -> Decimal:
    return Part.objects.get(pk=part.pk).quantity


def assert_consistent(part):
    """ADR-0012: a soma dos movimentos tem de igualar a cache."""
    assert selectors.movements_balance(part.id) == stock(part)


@pytest.fixture
def part():
    return PartFactory(name="Pastilhas dianteiras", sku="PAST-01")


# --- Motor de movimentos ------------------------------------------------------------


def test_weighted_average_cost_on_entries(part):
    with transaction.atomic():
        services.receive_stock(part=part, quantity=D(10), unit_cost=D(1000))
        services.receive_stock(part=part, quantity=D(5), unit_cost=D(1600))
    part.refresh_from_db()
    # (10 × 1000 + 5 × 1600) / 15 = 1200
    assert part.average_cost == D("1200.00")
    assert part.quantity == D(15)
    assert_consistent(part)


def test_entry_after_zero_stock_resets_average_cost(part):
    with transaction.atomic():
        services.receive_stock(part=part, quantity=D(2), unit_cost=D(1000))
    services.adjust_stock(part=part, delta=D(-2), reason="Avaria")
    with transaction.atomic():
        services.receive_stock(part=part, quantity=D(1), unit_cost=D(700))
    part.refresh_from_db()
    assert part.average_cost == D("700.00")


def test_stock_never_negative_unless_allowed(part):
    with transaction.atomic():
        services.receive_stock(part=part, quantity=D(2), unit_cost=D(100))

    with pytest.raises(Exception) as refused:
        services.adjust_stock(part=part, delta=D(-3), reason="Partiu")
    assert refused.value.get_codes() == "INSUFFICIENT_STOCK"
    assert stock(part) == D(2)

    oficina = Oficina.get()
    oficina.allow_negative_stock = True
    oficina.save()
    services.adjust_stock(part=part, delta=D(-3), reason="Venda ao balcão")
    assert stock(part) == D(-1)
    assert_consistent(part)


def test_issue_and_return_for_service_order(part):
    reference = part.pk  # qualquer UUID serve de referência à linha da OS
    with transaction.atomic():
        services.receive_stock(part=part, quantity=D(5), unit_cost=D(200))
        out = services.issue_stock(part=part, quantity=D(3), reference_id=reference)
        back = services.return_stock(
            part=part, quantity=D(1), unit_cost=out.unit_cost, reference_id=reference
        )

    assert (out.movement_type, back.movement_type) == ("SAIDA", "DEVOLUCAO")
    assert out.unit_cost == D("200.00")
    assert stock(part) == D(3)
    assert_consistent(part)
    with pytest.raises(Exception) as refused:
        services.reverse_movement(movement=out, reason="x")
    assert refused.value.get_codes() == "MOVEMENT_NOT_REVERSIBLE"


def test_saving_part_does_not_overwrite_stock(part):
    stale = Part.objects.get(pk=part.pk)
    with transaction.atomic():
        services.receive_stock(part=part, quantity=D(4), unit_cost=D(50))

    services.save_part(part=stale, name="Pastilhas (novo nome)", min_stock=D(2))

    fresh = Part.objects.get(pk=part.pk)
    assert fresh.quantity == D(4) and fresh.average_cost == D("50.00")
    assert fresh.min_stock == D(2)


def test_movements_are_immutable_and_corrected_by_inverse(part):
    with transaction.atomic():
        entry = services.receive_stock(part=part, quantity=D(4), unit_cost=D(300))
    with pytest.raises(RuntimeError):
        entry.reason = "x"
        entry.save()
    with pytest.raises(RuntimeError):
        entry.delete()

    inverse = services.reverse_movement(movement=entry, reason="Entrada em duplicado")
    with pytest.raises(Exception) as again:
        services.reverse_movement(movement=entry, reason="Outra vez")

    assert inverse.movement_type == MovementType.AJUSTE_NEG
    assert stock(part) == D(0)
    assert again.value.get_codes() == "MOVEMENT_ALREADY_REVERSED"
    assert StockMovement.objects.filter(part=part).count() == 2
    assert_consistent(part)


def test_stock_count_generates_adjustments(part):
    other_part = PartFactory()
    with transaction.atomic():
        services.receive_stock(part=part, quantity=D(10), unit_cost=D(100))
        services.receive_stock(part=other_part, quantity=D(4), unit_cost=D(100))
    count = services.open_count()
    services.record_counts(count=count, values=[{"part": part, "counted_quantity": D(7)}])

    services.close_count(count=count)

    assert stock(part) == D(7)  # contada: ajustada
    assert stock(other_part) == D(4)  # não contada: igual
    assert_consistent(part)
    with pytest.raises(Exception) as closed:
        services.close_count(count=count)
    assert closed.value.get_codes() == "COUNT_CLOSED"


def test_low_stock_parts_selector():
    low = PartFactory(min_stock=5)
    at_min = PartFactory(min_stock=2)
    fine = PartFactory(min_stock=1)
    PartFactory(min_stock=0)  # sem mínimo: sem alerta
    PartFactory(min_stock=5, is_active=False)  # inactiva: sem alerta
    with transaction.atomic():
        for item in (low, at_min, fine):
            services.receive_stock(part=item, quantity=D(2), unit_cost=D(10))

    assert set(selectors.low_stock_parts()) == {low, at_min}


# --- API e permissões --------------------------------------------------------------


def test_admin_registers_part_and_receives_stock(as_role):
    client = as_role("ADMIN")

    created = client.post(
        PARTS, {"sku": "oleo-5w30", "name": "Óleo 5W30", "unit": "L", "sale_price": "4500"}
    )
    duplicate = client.post(PARTS, {"sku": "OLEO-5W30", "name": "Outro"})
    received = client.post(
        url("part", created.json()["id"], "receive"),
        {"quantity": "20", "unit_cost": "3000"},
    )

    assert created.status_code == 201, created.json()
    assert created.json()["sku"] == "OLEO-5W30"
    assert created.json()["quantity"] == "0.000"
    assert code(duplicate) == "PART_SKU_EXISTS"
    assert received.json()["average_cost"] == "3000.00"
    assert received.json()["quantity"] == "20.000"


def test_mechanic_reads_but_cannot_adjust(as_role, part):
    mechanic = as_role("MECHANIC")

    assert mechanic.get(PARTS).status_code == 200
    response = mechanic.post(url("part", part, "adjust"), {"delta": "5", "reason": "x"})
    assert response.status_code == 403


def test_receptionist_cannot_register_parts(as_role):
    response = as_role("RECEPTIONIST").post(PARTS, {"sku": "X1", "name": "Filtro"})
    assert response.status_code == 403


def test_adjust_requires_reason(as_role, part):
    response = as_role("ADMIN").post(url("part", part, "adjust"), {"delta": "1"})
    assert response.status_code == 400


def test_parts_list_low_stock_filter(as_role):
    low = PartFactory(min_stock=5)
    fine = PartFactory(min_stock=1)
    with transaction.atomic():
        services.receive_stock(part=low, quantity=D(2), unit_cost=D(10))
        services.receive_stock(part=fine, quantity=D(2), unit_cost=D(10))
    client = as_role("ADMIN")

    results = client.get(PARTS, {"low_stock": "true"}).json()["results"]
    detail = client.get(url("part", low)).json()

    assert {r["id"] for r in results} == {str(low.pk)}
    assert results[0]["low_stock"] is True
    assert detail["min_stock"] == "5.000" and detail["quantity"] == "2.000"
    assert detail["low_stock"] is True


def test_movement_history_and_reverse_api(as_role, part):
    with transaction.atomic():
        entry = services.receive_stock(part=part, quantity=D(3), unit_cost=D(10))
    client = as_role("ADMIN")

    reversed_ = client.post(url("movement", entry, "reverse"), {"reason": "Engano"})
    history = client.get(MOVEMENTS, {"part": str(part.pk)}).json()["results"]

    assert reversed_.status_code == 200
    assert [m["movement_type"] for m in history] == ["AJUSTE_NEG", "ENTRADA"]
    assert history[1]["is_reversed"] is True


def test_only_one_open_count_at_a_time(as_role):
    client = as_role("ADMIN")

    first = client.post(COUNTS, {})
    second = client.post(COUNTS, {})

    assert first.status_code == 201
    assert code(second) == "COUNT_ALREADY_OPEN"
