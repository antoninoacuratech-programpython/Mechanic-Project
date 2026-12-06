"""Consultas de orçamentos, OS e tarefas com âmbito de perfil."""

from django.db.models import Q, QuerySet

from apps.accounts.models import Role, User
from apps.mechanics.models import Mechanic
from apps.mechanics.selectors import mechanic_for_user

from .models import Quote, ServiceOrder, ServiceOrderTask


def _orders_of_mechanic(mechanic: Mechanic | None) -> QuerySet[ServiceOrder]:
    """OS onde o mecânico tem tarefas ou é responsável (L(p)); nenhuma sem ficha."""
    if mechanic is None:
        return ServiceOrder.objects.none()
    mine = ServiceOrder.objects.filter(
        Q(tasks__mechanic=mechanic) | Q(responsible=mechanic)
    ).values("id")
    return ServiceOrder.objects.filter(id__in=mine)


def orders_for_user(user: User) -> QuerySet[ServiceOrder]:
    """Todas as OS; o Mecânico vê as OS onde tem tarefas ou é responsável (L(p))."""
    if user.role == Role.MECHANIC:
        queryset = _orders_of_mechanic(mechanic_for_user(user))
    else:
        queryset = ServiceOrder.objects.all()
    # `diagnostic` não entra no select_related: os serializers só usam o id.
    return queryset.select_related("customer", "vehicle", "responsible")


def quotes_for_user(user: User) -> QuerySet[Quote]:
    """Todos os orçamentos; o Mecânico só vê os das suas OS ou dos seus diagnósticos."""
    queryset = Quote.objects.all()
    if user.role == Role.MECHANIC:
        mechanic = mechanic_for_user(user)  # uma só consulta por pedido
        if mechanic is None:
            queryset = queryset.none()
        else:
            orders = _orders_of_mechanic(mechanic).values("id")
            queryset = queryset.filter(
                Q(service_order_id__in=orders) | Q(diagnostic__performed_by=mechanic)
            )
    return queryset.select_related("customer", "vehicle", "service_order")


def tasks_for_user(user: User) -> QuerySet[ServiceOrderTask]:
    """Tarefas das OS; o Mecânico só as suas."""
    queryset = ServiceOrderTask.objects.all()
    if user.role == Role.MECHANIC:
        mechanic = mechanic_for_user(user)
        queryset = queryset.none() if mechanic is None else queryset.filter(mechanic=mechanic)
    return queryset.select_related("service_order", "service_order__vehicle", "mechanic")


def part_requests_for_user(user: User):
    """Pedidos de peças das OS visíveis ao utilizador."""
    from .models import PartRequest

    return PartRequest.objects.filter(service_order__in=orders_for_user(user)).select_related(
        "service_order",
        "service_order__vehicle",
        "item",
        "item__part",
        "task",
        "requested_by",
        "validated_by",
        "reserved_by",
        "delivered_by",
        "purchase_item__purchase_order",
    )
