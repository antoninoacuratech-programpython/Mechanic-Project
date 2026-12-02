"""Formato único de erros da API (05_API_DOCUMENTATION.md §4).

    {"error": {"code", "message", "details", "fields", "request_id"}}

Erros não previstos devolvem 500 com mensagem genérica; o detalhe fica
apenas nos logs.
"""

import logging
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import OperationalError as DatabaseOperationalError
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views import defaults
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from .middleware import get_request_id

logger = logging.getLogger(__name__)


class DomainError(APIException):
    """Violação de uma regra de negócio (ex.: transição de estado inválida).

    Os services lançam esta excepção com um `code` estável, que o frontend
    pode tratar de forma específica.
    """

    status_code = status.HTTP_409_CONFLICT
    default_code = "DOMAIN_ERROR"
    default_detail = "A operação não é permitida no estado actual."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        details: dict[str, Any] | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(detail=message or self.default_detail, code=code or self.default_code)
        self.details = details or {}
        if status_code is not None:
            self.status_code = status_code


_CODE_BY_STATUS = {
    status.HTTP_400_BAD_REQUEST: "VALIDATION_ERROR",
    status.HTTP_401_UNAUTHORIZED: "NOT_AUTHENTICATED",
    status.HTTP_403_FORBIDDEN: "PERMISSION_DENIED",
    status.HTTP_404_NOT_FOUND: "NOT_FOUND",
    status.HTTP_405_METHOD_NOT_ALLOWED: "METHOD_NOT_ALLOWED",
    status.HTTP_406_NOT_ACCEPTABLE: "NOT_ACCEPTABLE",
    status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: "UNSUPPORTED_MEDIA_TYPE",
    status.HTTP_429_TOO_MANY_REQUESTS: "RATE_LIMITED",
}

_MESSAGE_BY_CODE = {
    "VALIDATION_ERROR": "Os dados enviados são inválidos.",
    "NOT_AUTHENTICATED": "É necessário iniciar sessão.",
    "PERMISSION_DENIED": "Não tem permissão para realizar esta operação.",
    "NOT_FOUND": "O recurso pedido não existe.",
    "METHOD_NOT_ALLOWED": "Método não permitido.",
    "RATE_LIMITED": "Demasiados pedidos. Tente novamente dentro de instantes.",
    "TOKEN_NOT_VALID": "A sua sessão expirou. Inicie sessão novamente.",
}

_GENERIC_CODES = frozenset({"not_authenticated", "permission_denied", "not_found", "error"})


def _specific_code(exc: Exception) -> str | None:
    """Código específico de uma APIException, incluindo detalhes em dicionário.

    O SimpleJWT devolve `{"detail", "code": "token_not_valid", "messages"}`.
    """
    if not isinstance(exc, APIException):
        return None
    codes = exc.get_codes()
    if isinstance(codes, str):
        return codes
    if isinstance(codes, dict) and isinstance(codes.get("code"), str):
        detail = exc.detail
        return str(detail["code"]) if isinstance(detail, dict) else codes["code"]
    return None


def _to_text(value: Any) -> Any:
    """Converte ErrorDetail (e estruturas aninhadas) em tipos JSON simples."""
    if isinstance(value, dict):
        return {key: _to_text(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_text(item) for item in value]
    return str(value)


def _body(
    code: str, message: str, *, details: dict | None = None, fields: dict | None = None
) -> dict:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "fields": fields or {},
            "request_id": get_request_id(),
        }
    }


def _from_query(context: dict) -> bool:
    """Pedido de leitura com filtros na query string (onde valores mal formados
    rebentam no ORM). Erros noutros sítios continuam a ser 500 e ficam no log."""
    request = context.get("request")
    return bool(request is not None and request.method == "GET" and request.query_params)


def api_exception_handler(exc: Exception, context: dict) -> Response:
    response = drf_exception_handler(exc, context)

    if response is None and isinstance(exc, DatabaseOperationalError):
        # BD inacessível (rede, DNS, servidor em baixo): falha temporária, não um
        # erro da aplicação. 503 diz ao cliente para tentar de novo.
        logger.error("Base de dados inacessível: %s", exc)
        return Response(
            _body(
                "SERVICE_UNAVAILABLE",
                "O serviço está temporariamente indisponível (sem ligação à base de dados). "
                "Tente novamente dentro de instantes.",
            ),
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    if (
        response is None
        and isinstance(exc, (DjangoValidationError, ValueError))
        and _from_query(context)
    ):
        # Filtro com valor mal formado (ex.: ?vehicle=abc, ?from=ontem): erro do
        # cliente, não do servidor. Não expõe a mensagem interna.
        return Response(
            _body("VALIDATION_ERROR", "Parâmetro de pesquisa inválido."),
            status=status.HTTP_400_BAD_REQUEST,
        )

    if response is None:
        logger.exception("Erro não tratado na API", exc_info=exc)
        return Response(
            _body("INTERNAL_ERROR", "Ocorreu um erro inesperado. Tente novamente mais tarde."),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, DomainError):
        response.data = _body(str(exc.get_codes()), str(exc.detail), details=exc.details)
        return response

    if isinstance(exc, ValidationError):
        detail = _to_text(exc.detail)
        if isinstance(detail, dict):
            non_field = detail.pop("non_field_errors", None)
            message = non_field[0] if non_field else _MESSAGE_BY_CODE["VALIDATION_ERROR"]
            response.data = _body("VALIDATION_ERROR", message, fields=detail)
        else:
            message = detail[0] if detail else _MESSAGE_BY_CODE["VALIDATION_ERROR"]
            response.data = _body("VALIDATION_ERROR", message)
        return response

    code = _CODE_BY_STATUS.get(response.status_code, "ERROR")
    specific = _specific_code(exc)
    if specific and specific not in _GENERIC_CODES:
        # Mantém códigos específicos (ex.: SESSION_REVOKED, TOKEN_NOT_VALID).
        code = specific.upper()
    detail = getattr(exc, "detail", None)
    if code in _MESSAGE_BY_CODE:
        # Mensagens fixas em português (o SimpleJWT responde em inglês).
        message = _MESSAGE_BY_CODE[code]
    elif isinstance(detail, str):
        message = str(detail)
    else:
        message = "Erro."
    response.data = _body(code, message)
    return response


# --- Erros fora das views DRF (rota inexistente, falha antes da view) --------
# Registados em config/urls.py. Só têm efeito com DEBUG=False; em
# desenvolvimento o Django mostra a página de diagnóstico.


def _is_api_request(request: HttpRequest) -> bool:
    return request.path.startswith("/api/")


def api_aware_not_found(request: HttpRequest, exception: Exception) -> HttpResponse:
    if _is_api_request(request):
        return JsonResponse(
            _body("NOT_FOUND", _MESSAGE_BY_CODE["NOT_FOUND"]), status=status.HTTP_404_NOT_FOUND
        )
    return defaults.page_not_found(request, exception)


def api_aware_server_error(request: HttpRequest) -> HttpResponse:
    if _is_api_request(request):
        return JsonResponse(
            _body("INTERNAL_ERROR", "Ocorreu um erro inesperado. Tente novamente mais tarde."),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    return defaults.server_error(request)
