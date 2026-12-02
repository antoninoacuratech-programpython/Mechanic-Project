from django.db import OperationalError
from django.urls import path
from rest_framework import serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import DomainError


class _Input(serializers.Serializer):
    name = serializers.CharField()

    def validate(self, attrs):
        if attrs["name"] == "global":
            raise serializers.ValidationError("Erro geral do formulário.")
        return attrs


class _ValidationView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        _Input(data=request.data).is_valid(raise_exception=True)
        return Response({})


class _DomainView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        raise DomainError(
            "Não é possível passar de CONCLUIDA para EM_EXECUCAO.",
            code="INVALID_TRANSITION",
            details={"from": "CONCLUIDA", "to": "EM_EXECUCAO"},
        )


class _PrivateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({})


class _CrashView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        raise RuntimeError("detalhe interno que não pode chegar ao cliente")


class _DatabaseDownView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        raise OperationalError("failed to resolve host 'db.example': getaddrinfo failed")


urlpatterns = [
    path("validation/", _ValidationView.as_view()),
    path("domain/", _DomainView.as_view()),
    path("private/", _PrivateView.as_view()),
    path("crash/", _CrashView.as_view()),
    path("db-down/", _DatabaseDownView.as_view()),
]


def _assert_error_shape(body):
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details", "fields", "request_id"}
    assert body["error"]["request_id"] not in ("", "-")


def test_field_validation_error(api_client, settings):
    settings.ROOT_URLCONF = __name__
    response = api_client.post("/validation/", {}, format="json")

    assert response.status_code == 400
    body = response.json()
    _assert_error_shape(body)
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "name" in body["error"]["fields"]


def test_non_field_validation_error_becomes_message(api_client, settings):
    settings.ROOT_URLCONF = __name__
    response = api_client.post("/validation/", {"name": "global"}, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["message"] == "Erro geral do formulário."
    assert response.json()["error"]["fields"] == {}


def test_domain_error_keeps_code_and_details(api_client, settings):
    settings.ROOT_URLCONF = __name__
    response = api_client.post("/domain/", {}, format="json")

    assert response.status_code == 409
    body = response.json()
    _assert_error_shape(body)
    assert body["error"]["code"] == "INVALID_TRANSITION"
    assert body["error"]["details"] == {"from": "CONCLUIDA", "to": "EM_EXECUCAO"}


def test_endpoints_are_private_by_default(api_client, settings):
    settings.ROOT_URLCONF = __name__
    response = api_client.get("/private/")

    # Sem autenticação configurada (Fase 1), o DRF responde 403.
    assert response.status_code in (401, 403)
    _assert_error_shape(response.json())


def test_unhandled_error_returns_generic_500(api_client, settings):
    settings.ROOT_URLCONF = __name__
    api_client.raise_request_exception = False
    response = api_client.get("/crash/")

    assert response.status_code == 500
    body = response.json()
    _assert_error_shape(body)
    assert body["error"]["code"] == "INTERNAL_ERROR"
    assert "detalhe interno" not in response.content.decode()


def test_unknown_api_route_returns_json_404(client):
    # Usa as rotas reais do projecto (config.urls) e DEBUG=False (settings de teste).
    response = client.get("/api/rota-que-nao-existe/")

    assert response.status_code == 404
    body = response.json()
    _assert_error_shape(body)
    assert body["error"]["code"] == "NOT_FOUND"


def test_unknown_non_api_route_keeps_html_404(client):
    response = client.get("/pagina-que-nao-existe/")

    assert response.status_code == 404
    assert response["Content-Type"].startswith("text/html")


def test_database_unreachable_returns_503(api_client, settings):
    """Sem ligação à BD: 503 com mensagem clara, sem detalhes internos."""
    settings.ROOT_URLCONF = __name__
    api_client.raise_request_exception = False
    response = api_client.get("/db-down/")

    assert response.status_code == 503
    body = response.json()
    _assert_error_shape(body)
    assert body["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert "db.example" not in body["error"]["message"]
