"""Consultas de diagnósticos com âmbito de oficina e de perfil (matriz 02 §3)."""

from django.db.models import Prefetch, QuerySet

from apps.accounts.models import Membership, Role
from apps.tenants.models import Tenant
from apps.workshops.selectors import accessible_workshop_ids

from .models import Diagnostic, DiagnosticPhoto, InspectionResult, InspectionTemplate


def diagnostics_for_membership(*, tenant: Tenant, membership: Membership) -> QuerySet[Diagnostic]:
    """Oficinas acessíveis; o Mecânico vê apenas os diagnósticos que realiza (CLA(p))."""
    queryset = Diagnostic.objects.filter(
        tenant=tenant,
        workshop_id__in=accessible_workshop_ids(tenant=tenant, membership=membership),
    )
    if membership.role == Role.MECHANIC:
        queryset = queryset.filter(performed_by__user_id=membership.user_id)
    return queryset.select_related(
        "workshop", "customer", "vehicle", "performed_by", "appointment", "template"
    )


def with_details(queryset: QuerySet[Diagnostic]) -> QuerySet[Diagnostic]:
    return queryset.prefetch_related(
        "symptoms",
        "findings",
        Prefetch("results", queryset=InspectionResult.objects.select_related("item")),
        Prefetch("photos", queryset=DiagnosticPhoto.objects.select_related("file")),
    )


def photos_for_membership(*, tenant: Tenant, membership: Membership) -> QuerySet[DiagnosticPhoto]:
    diagnostics = diagnostics_for_membership(tenant=tenant, membership=membership)
    return DiagnosticPhoto.objects.filter(tenant=tenant, diagnostic__in=diagnostics).select_related(
        "file"
    )


def default_template(tenant: Tenant) -> InspectionTemplate | None:
    return (
        InspectionTemplate.objects.filter(tenant=tenant, is_active=True)
        .order_by("created_at")
        .first()
    )
