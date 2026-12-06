"""Regras de RH: histórico de remunerações, comissões e folha mensal."""

from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import status

from apps.accounts.models import Role, User
from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.core.money import ZERO, money
from apps.mechanics.models import Mechanic
from apps.service_orders.models import ItemType, ServiceOrder, ServiceOrderItem, ServiceOrderTask

from .models import Compensation


def day_range(start: date, end: date) -> tuple[datetime, datetime]:
    """[início do dia `start`, início do dia seguinte a `end`), na hora local da oficina."""
    tz = timezone.get_current_timezone()
    return (
        timezone.make_aware(datetime.combine(start, time.min), tz),
        timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min), tz),
    )


def month_bounds(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


@transaction.atomic
def add_compensation(
    *,
    user: User | None = None,
    mechanic: Mechanic | None = None,
    base_salary: Decimal,
    commission_rate: Decimal = ZERO,
    valid_from: date,
    notes: str = "",
    actor=None,
    request=None,
) -> Compensation:
    """Nova condição de remuneração. As anteriores ficam como histórico."""
    if (user is None) == (mechanic is None):
        raise DomainError("Indique o utilizador ou o mecânico.", code="COMPENSATION_PERSON")
    if mechanic is not None and mechanic.user_id is not None:
        # Mecânico com acesso à aplicação: o registo fica no utilizador (uma só história).
        user, mechanic = mechanic.user, None
    if (
        user is not None
        and user.role in (Role.ADMIN, Role.MANAGER)
        and getattr(actor, "role", None) != Role.ADMIN
    ):
        raise DomainError(
            "Só o Administrador define a remuneração da Direcção.",
            code="ROLE_NOT_ALLOWED",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    try:
        with transaction.atomic():
            compensation = Compensation.objects.create(
                user=user,
                mechanic=mechanic,
                base_salary=money(base_salary),
                commission_rate=commission_rate,
                valid_from=valid_from,
                notes=notes.strip(),
                created_by=actor,
            )
    except IntegrityError as exc:
        raise DomainError(
            "Já existe uma condição com início nessa data. Escolha outra data.",
            code="COMPENSATION_DATE_EXISTS",
        ) from exc
    audit(
        "compensation.created",
        request=request,
        entity=compensation,
        changes={
            "person": user.email if user else mechanic.full_name,
            "base_salary": str(compensation.base_salary),
            "commission_rate": str(compensation.commission_rate),
            "valid_from": valid_from.isoformat(),
        },
    )
    return compensation


def current_compensations(on: date) -> dict[tuple[str, str], Compensation]:
    """Condição em vigor em `on`, por pessoa (`("user", id)` ou `("mechanic", id)`)."""
    current: dict[tuple[str, str], Compensation] = {}
    for comp in Compensation.objects.filter(valid_from__lte=on).order_by(
        "-valid_from", "-created_at"
    ):
        key = ("user", str(comp.user_id)) if comp.user_id else ("mechanic", str(comp.mechanic_id))
        current.setdefault(key, comp)
    return current


def labour_by_mechanic(start: date, end: date) -> dict[str, dict]:
    """Mão-de-obra (sem IVA) das OS entregues no período, repartida pelos mecânicos.

    Cada OS reparte-se pelo tempo trabalhado de cada mecânico nas suas tarefas;
    sem tempo registado, em partes iguais pelos mecânicos com tarefas.
    """
    since, until = day_range(start, end)
    orders = ServiceOrder.objects.filter(delivered_at__gte=since, delivered_at__lt=until)
    labour = dict(
        ServiceOrderItem.objects.filter(service_order__in=orders, item_type=ItemType.LABOUR)
        .values_list("service_order_id")
        .annotate(total=Sum("line_subtotal"))
    )
    seconds: dict = defaultdict(lambda: defaultdict(int))
    for order_id, mechanic_id, worked in ServiceOrderTask.objects.filter(
        service_order__in=orders
    ).values_list("service_order_id", "mechanic_id", "worked_seconds"):
        seconds[order_id][mechanic_id] += worked
    result: dict[str, dict] = defaultdict(lambda: {"labour": ZERO, "orders": 0, "seconds": 0})
    for order_id, per_mechanic in seconds.items():
        total_labour = labour.get(order_id) or ZERO
        total_seconds = sum(per_mechanic.values())
        for mechanic_id, worked in per_mechanic.items():
            share = (
                Decimal(worked) / Decimal(total_seconds)
                if total_seconds
                else Decimal(1) / Decimal(len(per_mechanic))
            )
            entry = result[str(mechanic_id)]
            entry["labour"] += total_labour * share
            entry["orders"] += 1
            entry["seconds"] += worked
    for entry in result.values():
        entry["labour"] = money(entry["labour"])
    return dict(result)


def _person(comp: Compensation) -> tuple[str, str, str, Mechanic | None]:
    """Nome, perfil e ficha de mecânico (se houver) da pessoa da remuneração."""
    if comp.user_id:
        user = comp.user
        mechanic = getattr(user, "mechanic_profile", None)
        return user.full_name, user.get_role_display(), user.email, mechanic
    return comp.mechanic.full_name, "Mecânico (sem acesso)", "", comp.mechanic


def payroll(year: int, month: int) -> dict:
    """Folha do mês: salário base em vigor no fim do mês + comissão sobre a mão-de-obra."""
    start, end = month_bounds(year, month)
    labour = labour_by_mechanic(start, end)
    current = current_compensations(end)
    comps = Compensation.objects.filter(pk__in=[c.pk for c in current.values()]).select_related(
        "user__mechanic_profile", "mechanic"
    )
    rows = []
    for comp in comps:
        name, role, email, mechanic = _person(comp)
        work = labour.get(str(mechanic.pk)) if mechanic else None
        base = work["labour"] if work else ZERO
        commission = money(base * comp.commission_rate / Decimal(100))
        rows.append(
            {
                "compensation": comp.pk,
                "name": name,
                "role": role,
                "email": email,
                "base_salary": comp.base_salary,
                "commission_rate": comp.commission_rate,
                "valid_from": comp.valid_from,
                "orders": work["orders"] if work else 0,
                "labour": base,
                "commission": commission,
                "total": comp.base_salary + commission,
            }
        )
    rows.sort(key=lambda r: r["name"].lower())
    return {
        "year": year,
        "month": month,
        "rows": rows,
        "base_total": sum((r["base_salary"] for r in rows), ZERO),
        "commission_total": sum((r["commission"] for r in rows), ZERO),
        "total": sum((r["total"] for r in rows), ZERO),
    }


def staff(on: date | None = None) -> list[dict]:
    """Colaboradores (utilizadores activos e mecânicos sem acesso) com a condição em vigor."""
    on = on or timezone.localdate()
    current = current_compensations(on)
    people = []
    for user in User.objects.filter(is_active=True).order_by("first_name", "last_name", "email"):
        comp = current.get(("user", str(user.pk)))
        people.append(
            {
                "kind": "user",
                "id": user.pk,
                "name": user.full_name,
                "role": user.get_role_display(),
                "email": user.email,
                "current": comp,
            }
        )
    for mechanic in Mechanic.objects.filter(user__isnull=True, is_active=True).order_by(
        "full_name"
    ):
        people.append(
            {
                "kind": "mechanic",
                "id": mechanic.pk,
                "name": mechanic.full_name,
                "role": "Mecânico (sem acesso)",
                "email": "",
                "current": current.get(("mechanic", str(mechanic.pk))),
            }
        )
    return people
