"""Painéis: números certos, acesso por perfil e número de consultas limitado."""

from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.dashboard import selectors
from apps.inventory.tests.factories import PartFactory
from apps.mechanics.models import Mechanic
from apps.service_orders.models import OrderStatus, QuoteStatus, TaskStatus
from apps.service_orders.tests.factories import QuoteFactory, ServiceOrderFactory, TaskFactory

pytestmark = pytest.mark.django_db


def stats(panel: dict) -> dict:
    return {s["key"]: s["value"] for s in panel["stats"]}


@pytest.fixture
def workload(mechanic_user):
    """Uma OS de cada estado relevante, orçamentos e peças (2 com estoque baixo)."""
    now = timezone.now()
    mine = Mechanic.objects.get(user=mechanic_user)
    open_mine = ServiceOrderFactory(responsible=mine)
    ServiceOrderFactory(status=OrderStatus.EM_EXECUCAO)
    ServiceOrderFactory(status=OrderStatus.CONCLUIDA, completed_at=now)
    ServiceOrderFactory(
        status=OrderStatus.ENTREGUE, completed_at=now, delivered_at=now, total=Decimal("50000")
    )
    ServiceOrderFactory(status=OrderStatus.CANCELADA)
    # Duas tarefas do mesmo mecânico na mesma OS: a OS conta uma só vez.
    TaskFactory(service_order=open_mine, mechanic=mine)
    TaskFactory(service_order=open_mine, mechanic=mine, status=TaskStatus.CONCLUIDA)
    QuoteFactory(
        status=QuoteStatus.RASCUNHO,
        service_order=open_mine,
        customer=open_mine.customer,
        vehicle=open_mine.vehicle,
    )
    QuoteFactory(status=QuoteStatus.ENVIADO)
    QuoteFactory(status=QuoteStatus.APROVADO, decided_at=now)
    QuoteFactory(status=QuoteStatus.REJEITADO, decided_at=now)
    PartFactory(min_stock=5, quantity=2)
    PartFactory(min_stock=5, quantity=5)
    PartFactory(min_stock=5, quantity=9)
    PartFactory(min_stock=0, quantity=0)  # mínimo zero = sem alerta
    return mine


def test_admin_panel_numbers(workload):
    data = stats(selectors.admin_panel())
    assert data["orders_pending"] == 2  # aberta + em execução
    assert data["orders_ready"] == 1
    assert data["deliveries_month"] == 1
    assert data["delivered_today_total"] == Decimal("50000")
    assert data["quotes_pending"] == 2
    assert data["quotes_approved"] == 1
    assert data["parts_total"] == 4
    assert data["low_stock"] == 2
    assert data["mechanics_total"] == 1


def test_reception_panel_numbers(workload):
    data = stats(selectors.reception_panel())
    assert data["quotes_rejected"] == 1
    assert data["deliveries_today"] == 1
    assert data["orders_ready"] == 1


def test_mechanic_sees_only_own_work_without_duplicates(workload, mechanic_user):
    data = stats(selectors.mechanic_panel(mechanic_user))
    assert data["orders_pending"] == 1
    assert data["tasks_open"] == 1
    assert data["quotes_pending"] == 1


def test_admin_panel_uses_few_queries(workload, django_assert_max_num_queries):
    with django_assert_max_num_queries(5):
        selectors.admin_panel()
    with django_assert_max_num_queries(3):
        selectors.reception_panel()


@pytest.mark.parametrize(
    ("role", "allowed"),
    [
        (Role.ADMIN, {"admin", "reception", "mechanic"}),
        (Role.RECEPTIONIST, {"reception"}),
        (Role.MECHANIC, {"mechanic"}),
    ],
)
def test_panel_access_by_role(as_role, role, allowed):
    client = as_role(role)
    for panel in ("admin", "reception", "mechanic"):
        response = client.get(reverse("panel", kwargs={"panel": panel}))
        assert response.status_code == (200 if panel in allowed else 403), (role, panel)


def test_unknown_panel_is_404(as_role):
    assert as_role(Role.ADMIN).get(reverse("panel", kwargs={"panel": "x"})).status_code == 404


def test_only_admin_changes_oficina(as_role, oficina):
    url = reverse("oficina")
    assert as_role(Role.RECEPTIONIST).patch(url, {"name": "X"}, format="json").status_code == 403
    response = as_role(Role.ADMIN).patch(url, {"name": "Auto Nova"}, format="json")
    assert response.status_code == 200
    assert response.json()["name"] == "Auto Nova"
