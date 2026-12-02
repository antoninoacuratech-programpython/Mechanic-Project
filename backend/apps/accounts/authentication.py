"""Autenticação JWT com resolução do contexto de empresa (06_SECURITY.md, T1).

Em cada pedido autenticado:
1. valida assinatura e expiração do access token (SimpleJWT);
2. confirma que o utilizador está activo e que `token_version` coincide
   (sessões terminadas ficam inválidas de imediato);
3. relê da BD a membership indicada no token e confirma que continua activa,
   que pertence ao utilizador e que a empresa pode operar.

Resultado: `request.membership` e `request.tenant` (ou None, para o Super
Administrador e para sessões que ainda não escolheram empresa).
"""

from rest_framework.request import Request
from rest_framework_simplejwt.authentication import JWTAuthentication

from .tokens import CLAIM_MEMBERSHIP, CLAIM_TOKEN_VERSION


class TenantJWTAuthentication(JWTAuthentication):
    def authenticate(self, request: Request):
        # Importação tardia: este módulo é carregado pelo DRF enquanto
        # `rest_framework.views` ainda está a inicializar (DEFAULT_AUTHENTICATION_CLASSES);
        # importar os services no topo criaria uma importação circular.
        from . import services

        result = super().authenticate(request)
        if result is None:
            return None
        user, token = result

        services.ensure_token_version(user, token.get(CLAIM_TOKEN_VERSION))
        membership = services.resolve_session_membership(user, token.get(CLAIM_MEMBERSHIP))

        tenant = membership.tenant if membership else None
        # Disponível tanto no Request do DRF como no HttpRequest do Django
        # (middleware, logs).
        for target in (request, request._request):
            target.membership = membership
            target.tenant = tenant
        # Utilizadores inactivos já são rejeitados pelo SimpleJWT (CHECK_USER_IS_ACTIVE).
        return user, token
