"""Identificador único por pedido (`request_id`).

O identificador é devolvido no cabeçalho `X-Request-ID`, incluído nas
respostas de erro da API e em todas as linhas de log, para permitir
correlacionar um erro reportado por um utilizador com os registos.
"""

import logging
import re
import uuid
from contextvars import ContextVar

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_INCOMING_ID = re.compile(r"^[A-Za-z0-9\-]{8,64}$")

_request_id: ContextVar[str] = ContextVar("request_id", default="-")


def get_request_id() -> str:
    return _request_id.get()


class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        # Aceita o identificador do proxy (Nginx) apenas se tiver formato seguro,
        # para evitar injecção de conteúdo nos logs.
        request_id = incoming if _VALID_INCOMING_ID.match(incoming) else uuid.uuid4().hex
        request.request_id = request_id
        token = _request_id.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            _request_id.reset(token)
        response[REQUEST_ID_HEADER] = request_id
        return response


class MaxBodySizeMiddleware:
    """Recusa pedidos maiores que `MAX_REQUEST_BODY_BYTES` **antes** de ler o corpo.

    O `DATA_UPLOAD_MAX_MEMORY_SIZE` do Django não limita ficheiros em multipart:
    um upload de vários GB seria escrito em disco antes de o serviço verificar o
    tamanho. Aqui decide-se pelo Content-Length (o Nginx deve ter o mesmo limite em
    `client_max_body_size`; pedidos sem Content-Length são tratados pelo servidor).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.conf import settings
        from django.http import JsonResponse

        limit = getattr(settings, "MAX_REQUEST_BODY_BYTES", 12 * 1024 * 1024)
        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0
        if length > limit:
            return JsonResponse(
                {
                    "error": {
                        "code": "PAYLOAD_TOO_LARGE",
                        "message": f"O pedido excede o máximo de {limit // (1024 * 1024)} MB.",
                        "details": {},
                        "fields": {},
                        "request_id": get_request_id(),
                    }
                },
                status=413,
            )
        return self.get_response(request)


class RequestIdLogFilter(logging.Filter):
    """Acrescenta `request_id` a cada registo de log."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True
