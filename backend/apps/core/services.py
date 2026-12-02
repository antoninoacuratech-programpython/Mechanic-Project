"""Serviços partilhados por todo o sistema."""

import re

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import DocumentSequence


def normalize_nif(nif: str) -> str:
    """NIF em maiúsculas, sem espaços nem separadores."""
    return re.sub(r"[\s.\-/]", "", nif or "").upper()


def next_document_number(*, doc_type: str, prefix: str) -> str:
    """Próximo número `<PREFIXO>-<ANO>-<NNNNNN>` (ex.: `OS-2026-000123`).

    Tem de correr dentro de uma transacção: a linha do contador fica bloqueada
    até ao fim, e um rollback devolve o número (sem saltos).
    """
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("next_document_number exige uma transacção (transaction.atomic).")
    year = timezone.localdate().year
    # SELECT ... FOR UPDATE: a linha fica bloqueada até ao fim da transacção. Se não
    # existir, é criada (num savepoint); numa corrida de criação, o get_or_create
    # volta a ler com bloqueio e espera pela transacção concorrente.
    sequence, _ = DocumentSequence.objects.select_for_update().get_or_create(
        doc_type=doc_type, year=year
    )
    value = sequence.last_value + 1  # lido sob bloqueio: nenhum outro pedido o altera
    DocumentSequence.objects.filter(pk=sequence.pk).update(
        last_value=F("last_value") + 1, updated_at=timezone.now()
    )
    return f"{prefix}-{year}-{value:06d}"
