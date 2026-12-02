from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class StoredFile(BaseModel):
    """Metadados de um ficheiro guardado (ADR-0010).

    O conteúdo fica em `<módulo>/<aaaa>/<mm>/<uuid>.<ext>`, fora da raiz web;
    só é servido por views que verificam a permissão do objecto-pai (T7).
    """

    module = models.CharField("módulo", max_length=40)
    path = models.CharField("caminho", max_length=255, unique=True, editable=False)
    original_name = models.CharField("nome original", max_length=255, blank=True)
    content_type = models.CharField("tipo", max_length=60)
    size = models.PositiveBigIntegerField("tamanho (bytes)")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "ficheiro"
        verbose_name_plural = "ficheiros"
        indexes = [models.Index(fields=["module"])]

    def __str__(self) -> str:
        return self.original_name or self.path
