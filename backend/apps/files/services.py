"""Guardar, servir e apagar ficheiros (ADR-0010; 06_SECURITY.md — Uploads).

Regras:
- o tipo é identificado pelo **conteúdo** (assinatura dos primeiros bytes), nunca
  pela extensão ou pelo Content-Type enviado pelo cliente;
- tamanho máximo 10 MB;
- nome gerado (UUID): o nome original só fica nos metadados.
"""

import logging
import uuid

from django.core.files.storage import default_storage
from django.http import FileResponse
from django.utils import timezone
from rest_framework import serializers

from .models import StoredFile
from .selectors import MB

logger = logging.getLogger(__name__)

MAX_BYTES = 10 * MB

# tipo → (extensão, verificação dos primeiros bytes)
_SIGNATURES = {
    "image/jpeg": ("jpg", lambda head: head.startswith(b"\xff\xd8\xff")),
    "image/png": ("png", lambda head: head.startswith(b"\x89PNG\r\n\x1a\n")),
    "image/webp": ("webp", lambda head: head[:4] == b"RIFF" and head[8:12] == b"WEBP"),
    "application/pdf": ("pdf", lambda head: head.startswith(b"%PDF-")),
}
IMAGE_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})


def detect_type(head: bytes) -> str | None:
    for content_type, (_, matches) in _SIGNATURES.items():
        if matches(head):
            return content_type
    return None


def _invalid(message: str) -> serializers.ValidationError:
    return serializers.ValidationError({"file": [message]})


def store_file(*, module: str, upload, actor=None, allowed=IMAGE_TYPES) -> StoredFile:
    """Valida e guarda `upload` (UploadedFile). Erros de validação em `file`."""
    if upload.size > MAX_BYTES:
        raise _invalid("O ficheiro excede o máximo de 10 MB.")
    if upload.size == 0:
        raise _invalid("O ficheiro está vazio.")
    upload.seek(0)
    head = upload.read(16)
    upload.seek(0)
    content_type = detect_type(head)
    if content_type is None or content_type not in allowed:
        raise _invalid("Tipo de ficheiro não permitido (use JPEG, PNG ou WEBP).")

    extension = _SIGNATURES[content_type][0]
    today = timezone.localdate()
    path = default_storage.save(
        f"{module}/{today:%Y}/{today:%m}/{uuid.uuid4().hex}.{extension}", upload
    )
    try:
        return StoredFile.objects.create(
            module=module,
            path=path,
            original_name=(upload.name or "")[:255],
            content_type=content_type,
            size=upload.size,
            uploaded_by=actor,
        )
    except Exception:
        default_storage.delete(path)  # não deixar ficheiros órfãos
        raise


def file_response(stored: StoredFile) -> FileResponse:
    """Resposta com o conteúdo. Quem chama já verificou a permissão.

    Em produção (Nginx) pode ser trocada por X-Accel-Redirect sem mudar a API.
    """
    response = FileResponse(
        default_storage.open(stored.path, "rb"), content_type=stored.content_type
    )
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    # Nome seguro (UUID) e conteúdo isolado: mesmo que um ficheiro malicioso passe
    # a verificação de assinatura, o browser não executa scripts nem o liga à app.
    extension = _SIGNATURES.get(stored.content_type, ("bin", None))[0]
    disposition = "inline" if stored.content_type in IMAGE_TYPES else "attachment"
    response["Content-Disposition"] = f'{disposition}; filename="{stored.pk}.{extension}"'
    response["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; sandbox"
    response["Cross-Origin-Resource-Policy"] = "same-site"
    return response


def delete_file(stored: StoredFile) -> None:
    """Apaga o registo e o conteúdo. Se o ficheiro estiver bloqueado (ex.: a ser
    descarregado nesse momento), o registo sai na mesma e o ficheiro fica como
    órfão registado no log — a operação do utilizador não falha por isso."""
    path = stored.path
    stored.delete()
    try:
        default_storage.delete(path)
    except OSError:
        logger.warning("Ficheiro órfão (não foi possível apagar): %s", path, exc_info=True)
