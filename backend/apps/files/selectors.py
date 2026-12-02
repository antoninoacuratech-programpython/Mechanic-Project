from django.db.models import Sum

from .models import StoredFile

MB = 1024 * 1024


def storage_used_bytes() -> int:
    """Espaço total ocupado pelos ficheiros guardados."""
    return StoredFile.objects.aggregate(total=Sum("size"))["total"] or 0
