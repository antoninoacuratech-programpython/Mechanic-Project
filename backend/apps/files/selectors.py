import math

from django.db.models import Sum

from apps.tenants.models import Tenant

from .models import StoredFile

MB = 1024 * 1024


def storage_used_bytes(tenant: Tenant) -> int:
    return StoredFile.objects.filter(tenant=tenant).aggregate(total=Sum("size"))["total"] or 0


def storage_used_mb(tenant: Tenant) -> int:
    """Utilização para o limite do plano, arredondada para cima (1 byte conta como 1 MB)."""
    return math.ceil(storage_used_bytes(tenant) / MB)
