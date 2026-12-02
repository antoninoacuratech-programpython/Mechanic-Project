"""Consultas de diagnósticos com âmbito de perfil (matriz 02 §3)."""

from django.db.models import Prefetch, QuerySet

from apps.accounts.models import Role, User

from .models import Diagnostic, DiagnosticPhoto, InspectionResult, InspectionTemplate


def diagnostics_for_user(user: User) -> QuerySet[Diagnostic]:
    """Todos os diagnósticos; o Mecânico vê apenas os que realiza (CLA(p))."""
    queryset = Diagnostic.objects.all()
    if user.role == Role.MECHANIC:
        queryset = queryset.filter(performed_by__user_id=user.id)
    return queryset.select_related("customer", "vehicle", "performed_by", "appointment", "template")


def with_details(queryset: QuerySet[Diagnostic]) -> QuerySet[Diagnostic]:
    return queryset.prefetch_related(
        "symptoms",
        "findings",
        "template__items",
        Prefetch("results", queryset=InspectionResult.objects.select_related("item")),
        Prefetch("photos", queryset=DiagnosticPhoto.objects.select_related("file")),
    )


def photos_for_user(user: User) -> QuerySet[DiagnosticPhoto]:
    return DiagnosticPhoto.objects.filter(diagnostic__in=diagnostics_for_user(user)).select_related(
        "file"
    )


def default_template() -> InspectionTemplate | None:
    return InspectionTemplate.objects.filter(is_active=True).order_by("created_at").first()
