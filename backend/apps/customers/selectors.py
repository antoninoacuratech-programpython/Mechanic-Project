"""Consultas de clientes, sempre com empresa."""

from django.db.models import Count, Q, QuerySet

from apps.core.phone import InvalidPhone, normalize_phone
from apps.tenants.models import Tenant
from apps.tenants.services import normalize_nif

from .models import Customer


def customers_for_tenant(tenant: Tenant) -> QuerySet[Customer]:
    """Clientes com o número de veículos activos (sem consultas N+1).

    A contagem usa a relação inversa `vehicles` (app `vehicles`), resolvida por
    nome — `customers` não importa `vehicles`.
    """
    return Customer.objects.filter(tenant=tenant).annotate(
        vehicle_count=Count("vehicles", filter=Q(vehicles__is_active=True), distinct=True)
    )


def search_filter(term: str) -> Q:
    """Pesquisa por nome, NIF, e-mail, telefone (normalizado) ou matrícula (RF-CUS-03)."""
    term = (term or "").strip()
    if not term:
        return Q()
    query = Q(name__icontains=term) | Q(email__icontains=term)
    nif = normalize_nif(term)
    if nif:
        query |= Q(nif__icontains=nif)
    try:
        phone = normalize_phone(term)
    except InvalidPhone:
        phone = ""
    digits = "".join(ch for ch in term if ch.isdigit())
    if phone:
        query |= Q(phone=phone)
    elif len(digits) >= 4:
        query |= Q(phone__contains=digits)
    plate = "".join(ch for ch in term.upper() if ch.isalnum())
    if len(plate) >= 3:
        query |= Q(vehicles__plate_normalized__contains=plate)
    return query
