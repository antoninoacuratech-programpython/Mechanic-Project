from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.tenants.models import Tenant

from .services import ensure_default_template


@receiver(post_save, sender=Tenant, dispatch_uid="diagnostics_default_template")
def create_default_template(sender, instance: Tenant, created: bool, **kwargs) -> None:
    """Cada empresa nova começa com a checklist "Inspecção geral" (RF-DIA-03)."""
    if created and not kwargs.get("raw"):
        ensure_default_template(instance)
