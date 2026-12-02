"""Número de consultas das contagens de inventário: não cresce com o número de linhas."""

from decimal import Decimal

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.inventory import selectors, services
from apps.inventory.models import MovementType, Part, StockCountLine, StockMovement

from .factories import PartFactory

pytestmark = pytest.mark.django_db

COUNTS = reverse("inventory:count-list")


def count_url(pk, name):
    return reverse(f"inventory:count-{name}", kwargs={"pk": pk})


def open_count_with_parts(client, n: int):
    """Contagem aberta só com `n` peças activas, cada uma com 10 em stock."""
    Part.objects.update(is_active=False)  # peças de medições anteriores ficam de fora
    parts = [PartFactory() for _ in range(n)]
    with transaction.atomic():
        for part in parts:
            services.receive_stock(part=part, quantity=Decimal(10), unit_cost=Decimal(100))
    count = client.post(COUNTS, {}).json()
    # Metade a mais, metade a menos: todas as linhas geram ajuste.
    lines = [
        {"part": str(part.pk), "counted_quantity": "12" if i % 2 else "7"}
        for i, part in enumerate(parts)
    ]
    return count["id"], parts, lines


def measure(client, n: int) -> tuple[int, int]:
    count_id, _, lines = open_count_with_parts(client, n)
    with CaptureQueriesContext(connection) as record:
        assert client.post(count_url(count_id, "record"), {"lines": lines}).status_code == 200
    with CaptureQueriesContext(connection) as close:
        assert client.post(count_url(count_id, "close")).status_code == 200
    return len(record), len(close)


def test_record_and_close_count_queries_do_not_grow_with_lines(
    as_role, django_assert_max_num_queries
):
    client = as_role("ADMIN")
    record_2, close_2 = measure(client, 2)
    record_10, close_10 = measure(client, 10)
    assert record_10 == record_2
    assert close_10 == close_2

    # 20 linhas: o mesmo número de consultas que 2.
    count_id, parts, lines = open_count_with_parts(client, 20)
    with django_assert_max_num_queries(record_2):
        response = client.post(count_url(count_id, "record"), {"lines": lines})
    assert response.status_code == 200, response.content
    with django_assert_max_num_queries(close_2):
        response = client.post(count_url(count_id, "close"))
    assert response.status_code == 200, response.content

    # O resultado é o mesmo de antes: stock = contado, movimentos coerentes.
    for i, part in enumerate(parts):
        part.refresh_from_db()
        assert part.quantity == Decimal(12 if i % 2 else 7)
        assert selectors.movements_balance(part.id) == part.quantity
    lines = StockCountLine.objects.filter(count_id=count_id).select_related("adjustment")
    assert all(line.adjustment is not None for line in lines)
    adjustments = StockMovement.objects.filter(reference_id=count_id)
    assert adjustments.filter(movement_type=MovementType.AJUSTE_POS).count() == 10
    assert adjustments.filter(movement_type=MovementType.AJUSTE_NEG).count() == 10


def test_record_count_keeps_validation_errors(as_role):
    client = as_role("ADMIN")
    count_id, parts, _ = open_count_with_parts(client, 2)
    outside = PartFactory(is_active=False)
    response = client.post(
        count_url(count_id, "record"),
        {
            "lines": [
                {"part": str(parts[0].pk), "counted_quantity": "1"},
                {"part": "00000000-0000-0000-0000-000000000000", "counted_quantity": "1"},
            ]
        },
    )
    assert response.status_code == 400
    assert "Registo não encontrado." in str(response.json())

    response = client.post(
        count_url(count_id, "record"),
        {"lines": [{"part": str(outside.pk), "counted_quantity": "1"}]},
    )
    assert response.status_code == 400
    assert "Peça fora desta contagem." in str(response.json())
