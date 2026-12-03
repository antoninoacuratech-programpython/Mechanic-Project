"""Endpoints de saúde, usados pelo Docker, Nginx e monitorização.

São os únicos endpoints públicos da Fase 1 e não revelam detalhes internos.
"""

from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpRequest
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import health
from .serializers import LivenessSerializer, ReadinessSerializer


class LivenessView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Saúde"],
        summary="Processo activo",
        description=(
            "Indica que o processo da API está a responder. Não verifica dependências. Público."
        ),
        responses={200: LivenessSerializer},
    )
    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


def frontend_index(request: HttpRequest) -> FileResponse:
    """index.html do build Web; as rotas da SPA são resolvidas no browser."""
    index = Path(settings.FRONTEND_DIST) / "index.html"
    if not index.is_file():
        raise Http404
    return FileResponse(index.open("rb"), content_type="text/html; charset=utf-8")


class ReadinessView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Saúde"],
        summary="Pronto a receber pedidos",
        description=(
            "Verifica a ligação à base de dados e ao Redis. Devolve 503 se alguma "
            "dependência estiver indisponível. Público."
        ),
        responses={200: ReadinessSerializer, 503: ReadinessSerializer},
    )
    def get(self, request: Request) -> Response:
        components = health.readiness()
        healthy = health.is_ready(components)
        return Response(
            {"status": "ok" if healthy else "unavailable", "components": components},
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )
