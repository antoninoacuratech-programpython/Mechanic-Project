from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.tenants.models import Tenant

from .services import ensure_default_specialties


@receiver(post_save, sender=Tenant, dispatch_uid="mechanics_default_specialties")
def create_default_specialties(sender, instance: Tenant, created: bool, **kwargs) -> None:
    """Cada empresa nova começa com as especialidades habituais (RF-MEC-02)."""
    if created and not kwargs.get("raw"):
        ensure_default_specialties(instance)
