"""Consultas de clientes."""

from django.db.models import Count, Q, QuerySet

from apps.core.phone import InvalidPhone, normalize_phone
from apps.core.services import normalize_nif

from .models import Customer


def customers_with_vehicle_count() -> QuerySet[Customer]:
    """Clientes com o número de veículos activos (sem consultas N+1).

    A contagem usa a relação inversa `vehicles` (app `vehicles`), resolvida por
    nome — `customers` não importa `vehicles`.
    """
    # Um único JOIN com veículos (a pesquisa usa subconsulta): cada veículo conta uma
    # vez, sem precisar de COUNT(DISTINCT).
    return Customer.objects.annotate(
        vehicle_count=Count("vehicles", filter=Q(vehicles__is_active=True))
    )


def search_filter(term: str) -> Q:
    """Pesquisa por nome, NIF, e-mail, telefone (normalizado) ou matrícula (RF-CUS-03)."""
    term = (term or "").strip()
    if not term:
        return Q()
    query = Q(name__icontains=term)
    if "@" in term:
        query |= Q(email__icontains=term)
    digits = "".join(ch for ch in term if ch.isdigit())
    nif = normalize_nif(term) if digits else ""
    if nif:
        query |= Q(nif__icontains=nif)
    try:
        phone = normalize_phone(term)
    except InvalidPhone:
        phone = ""
    if phone:
        query |= Q(phone=phone)
    elif len(digits) >= 4:
        query |= Q(phone__contains=digits)
    plate = "".join(ch for ch in term.upper() if ch.isalnum())
    if len(plate) >= 3:
        query |= Q(vehicles__plate_normalized__contains=plate)
    return query
