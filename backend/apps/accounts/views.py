"""Endpoints de autenticação (05_API_DOCUMENTATION.md §3).

Views finas: validam a entrada, delegam nos services e formatam a resposta.
"""

from django.conf import settings
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.utils import datetime_from_epoch

from apps.core.exceptions import DomainError

from . import selectors, services
from .models import Membership, User
from .permissions_registry import permissions_for_role
from .serializers import (
    AcceptInvitationSerializer,
    ChangePasswordSerializer,
    ForgotPasswordSerializer,
    InvitationPreviewSerializer,
    LoginSerializer,
    RefreshSerializer,
    ResetPasswordSerializer,
    SelectTenantSerializer,
    SessionSerializer,
    TokenResponseSerializer,
)
from .tokens import CLAIM_CLIENT, ClientType

TAG = "Autenticação"

# Cabeçalho exigido quando o refresh vem do cookie. Não é "CORS-safelisted",
# por isso um site de terceiros não o consegue enviar sem autorização CORS:
# protege o cookie contra pedidos forjados (CSRF), além do SameSite=Strict.
CSRF_HEADER = "X-Requested-With"


def _session_payload(user: User, membership: Membership | None) -> dict:
    return SessionSerializer(
        {
            "user": user,
            "active_membership": membership,
            "memberships": list(selectors.memberships_for_user(user)),
            "requires_tenant_selection": membership is None and not user.is_platform_admin,
            "permissions": permissions_for_role(membership.role) if membership else [],
        }
    ).data


def _token_response(result: services.SessionResult, status_code: int = 200) -> Response:
    tokens = result.tokens
    body = {
        "access": str(tokens.access),
        "access_expires_at": datetime_from_epoch(tokens.access["exp"]),
        "session": _session_payload(result.user, result.membership),
    }
    if tokens.client == ClientType.MOBILE:
        body["refresh"] = str(tokens.refresh)

    # `body` já está serializado; TokenResponseSerializer descreve-o no OpenAPI.
    response = Response(body, status=status_code)
    if tokens.client == ClientType.WEB:
        response.set_cookie(
            settings.AUTH_REFRESH_COOKIE_NAME,
            str(tokens.refresh),
            max_age=tokens.refresh_lifetime_seconds,
            path=settings.AUTH_REFRESH_COOKIE_PATH,
            secure=settings.AUTH_REFRESH_COOKIE_SECURE,
            httponly=True,
            samesite=settings.AUTH_REFRESH_COOKIE_SAMESITE,
        )
    return response


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        settings.AUTH_REFRESH_COOKIE_NAME,
        path=settings.AUTH_REFRESH_COOKIE_PATH,
        samesite=settings.AUTH_REFRESH_COOKIE_SAMESITE,
    )


def _raw_refresh(request: Request, body_value: str | None) -> str | None:
    """Refresh do corpo (mobile) ou do cookie (Web, com verificação anti-CSRF)."""
    if body_value:
        return body_value
    cookie_value = request.COOKIES.get(settings.AUTH_REFRESH_COOKIE_NAME)
    if cookie_value and not request.headers.get(CSRF_HEADER):
        raise DomainError(
            f"Pedido recusado: falta o cabeçalho {CSRF_HEADER}.",
            code="CSRF_CHECK_FAILED",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return cookie_value


class PublicAuthEndpoint(APIView):
    """Base dos endpoints públicos de sessão (login, refresh, logout).

    Sem classes de autenticação (um access token expirado no cabeçalho não pode
    bloquear o login nem o refresh). Declara o cabeçalho WWW-Authenticate para
    que as falhas de sessão respondam 401 e não 403: o DRF converte 401 em 403
    quando a view não indica esquema de autenticação, e o frontend depende do
    401 para pedir novo login.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request: Request) -> str:
        return 'Bearer realm="api"'


_TOKEN_RESPONSES = {
    200: TokenResponseSerializer,
    400: OpenApiResponse(description="VALIDATION_ERROR"),
}


class LoginView(PublicAuthEndpoint):
    @extend_schema(
        tags=[TAG],
        summary="Iniciar sessão",
        description=(
            "Público. Com uma única empresa disponível, a sessão fica associada a ela; "
            "com várias, `session.requires_tenant_selection` é verdadeiro e o cliente deve "
            "chamar `select-tenant`. Erros: 401 INVALID_CREDENTIALS (credenciais erradas ou "
            "conta inactiva — mensagem idêntica), 403 NO_MEMBERSHIP, 403 TENANT_SUSPENDED."
        ),
        request=LoginSerializer,
        responses={
            **_TOKEN_RESPONSES,
            401: OpenApiResponse(description="INVALID_CREDENTIALS"),
            403: OpenApiResponse(description="NO_MEMBERSHIP | TENANT_SUSPENDED"),
        },
    )
    def post(self, request: Request) -> Response:
        data = LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = services.login(**data.validated_data, request=request)
        return _token_response(result)


class RefreshView(PublicAuthEndpoint):
    @extend_schema(
        tags=[TAG],
        summary="Renovar sessão (rotação)",
        description=(
            "Público. Mobile: envia `refresh` no corpo. Web: o refresh é lido do cookie "
            f"HttpOnly e o pedido tem de incluir o cabeçalho `{CSRF_HEADER}`. O refresh "
            "usado fica inválido; reutilizá-lo devolve 401 TOKEN_NOT_VALID."
        ),
        request=RefreshSerializer,
        responses={
            **_TOKEN_RESPONSES,
            401: OpenApiResponse(
                description="TOKEN_NOT_VALID | SESSION_REVOKED | MEMBERSHIP_REVOKED"
            ),
            403: OpenApiResponse(description="CSRF_CHECK_FAILED | TENANT_SUSPENDED"),
        },
    )
    def post(self, request: Request) -> Response:
        data = RefreshSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        raw = _raw_refresh(request, data.validated_data.get("refresh"))
        if not raw:
            raise DomainError(
                "Sessão não encontrada. Inicie sessão novamente.",
                code="TOKEN_NOT_VALID",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        return _token_response(services.refresh_session(raw_refresh=raw))


class SelectTenantView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=[TAG],
        summary="Escolher a empresa activa",
        description=(
            "Requer autenticação. Só aceita vínculos do próprio utilizador "
            "(404 MEMBERSHIP_NOT_FOUND caso contrário). Emite tokens novos e, na Web, "
            "invalida o refresh anterior."
        ),
        request=SelectTenantSerializer,
        responses={
            **_TOKEN_RESPONSES,
            403: OpenApiResponse(description="TENANT_SUSPENDED"),
            404: OpenApiResponse(description="MEMBERSHIP_NOT_FOUND"),
        },
    )
    def post(self, request: Request) -> Response:
        data = SelectTenantSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        client = request.auth.get(CLAIM_CLIENT) or ClientType.WEB
        result = services.select_tenant(
            user=request.user,
            membership_id=data.validated_data["membership_id"],
            client=client,
            previous_refresh=request.COOKIES.get(settings.AUTH_REFRESH_COOKIE_NAME),
        )
        return _token_response(result)


class LogoutView(PublicAuthEndpoint):
    @extend_schema(
        tags=[TAG],
        summary="Terminar sessão",
        description=(
            "Público e idempotente. Invalida o refresh (corpo ou cookie) e apaga o cookie."
        ),
        request=RefreshSerializer,
        responses={204: None, 403: OpenApiResponse(description="CSRF_CHECK_FAILED")},
    )
    def post(self, request: Request) -> Response:
        data = RefreshSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.logout(raw_refresh=_raw_refresh(request, data.validated_data.get("refresh")))
        response = Response(status=status.HTTP_204_NO_CONTENT)
        _clear_refresh_cookie(response)
        return response


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=[TAG],
        summary="Sessão actual",
        description=(
            "Requer autenticação. Utilizador, empresa activa, perfil, lista de empresas e "
            "permissões efectivas (códigos RBAC da empresa activa)."
        ),
        responses={200: SessionSerializer},
    )
    def get(self, request: Request) -> Response:
        return Response(_session_payload(request.user, request.membership))


# --- Palavra-passe e aceitação de convites (Tarefa 2.5) --------------------------


class ForgotPasswordView(PublicAuthEndpoint):
    throttle_scope = "password_reset"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        tags=[TAG],
        summary="Pedir recuperação de palavra-passe",
        description=(
            "Público, limitado a 5 pedidos/hora por IP. Responde sempre 204, exista ou não a "
            "conta (não revela e-mails registados). O e-mail contém um endereço válido 30 min."
        ),
        request=ForgotPasswordSerializer,
        responses={204: None, 429: OpenApiResponse(description="RATE_LIMITED")},
    )
    def post(self, request: Request) -> Response:
        data = ForgotPasswordSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.request_password_reset(email=data.validated_data["email"], request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResetPasswordView(PublicAuthEndpoint):
    throttle_scope = "password_reset"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        tags=[TAG],
        summary="Redefinir palavra-passe",
        description=(
            "Público. `uid` e `token` vêm do endereço enviado por e-mail (uso único). "
            "Termina todas as sessões do utilizador. Erros: 400 RESET_TOKEN_INVALID, "
            "400 VALIDATION_ERROR (palavra-passe fraca, em `fields.new_password`)."
        ),
        request=ResetPasswordSerializer,
        responses={204: None, 400: OpenApiResponse(description="RESET_TOKEN_INVALID")},
    )
    def post(self, request: Request) -> Response:
        data = ResetPasswordSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.reset_password(**data.validated_data, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=[TAG],
        summary="Alterar a própria palavra-passe",
        description=(
            "Requer autenticação. Termina TODAS as sessões, incluindo a actual: o cliente "
            "deve pedir novo login. Erros em `fields.current_password` / `fields.new_password`."
        ),
        request=ChangePasswordSerializer,
        responses={204: None, 400: OpenApiResponse(description="VALIDATION_ERROR")},
    )
    def post(self, request: Request) -> Response:
        data = ChangePasswordSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.change_password(user=request.user, **data.validated_data, request=request)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        _clear_refresh_cookie(response)
        return response


class InvitationPreviewView(PublicAuthEndpoint):
    throttle_scope = "invitation_accept"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        tags=[TAG],
        summary="Consultar convite",
        description=(
            "Público. Mostra a empresa e o perfil antes de aceitar. 400 INVITATION_INVALID."
        ),
        parameters=[OpenApiParameter("token", str, required=True)],
        responses={
            200: InvitationPreviewSerializer,
            400: OpenApiResponse(description="INVITATION_INVALID"),
        },
    )
    def get(self, request: Request) -> Response:
        invitation = services.get_pending_invitation(request.query_params.get("token", ""))
        return Response(
            InvitationPreviewSerializer(
                {
                    "company": invitation.tenant.trade_name,
                    "email": invitation.email,
                    "role": invitation.role,
                    "role_label": invitation.get_role_display(),
                    "has_account": User.objects.filter(email=invitation.email).exists(),
                }
            ).data
        )


class AcceptInvitationView(PublicAuthEndpoint):
    throttle_scope = "invitation_accept"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(
        tags=[TAG],
        summary="Aceitar convite",
        description=(
            "Público. Sem conta: cria-a com a palavra-passe indicada. Com conta: exige a "
            "palavra-passe actual. Devolve a sessão já associada à empresa (como o login). "
            "Erros: 400 INVITATION_INVALID, 401 INVALID_CREDENTIALS, 403 PLAN_LIMIT_REACHED."
        ),
        request=AcceptInvitationSerializer,
        responses={**_TOKEN_RESPONSES, 401: OpenApiResponse(description="INVALID_CREDENTIALS")},
    )
    def post(self, request: Request) -> Response:
        data = AcceptInvitationSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return _token_response(services.accept_invitation(**data.validated_data, request=request))
