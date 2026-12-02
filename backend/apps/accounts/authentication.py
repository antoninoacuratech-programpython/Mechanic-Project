"""Autenticação JWT (06_SECURITY.md, T1).

Em cada pedido autenticado:
1. valida assinatura e expiração do access token (SimpleJWT);
2. confirma que o utilizador está activo e que `token_version` coincide
   (sessões terminadas ficam inválidas de imediato).
"""

from rest_framework.request import Request
from rest_framework_simplejwt.authentication import JWTAuthentication

from .tokens import CLAIM_TOKEN_VERSION


class UserJWTAuthentication(JWTAuthentication):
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
        # Utilizadores inactivos já são rejeitados pelo SimpleJWT (CHECK_USER_IS_ACTIVE).
        return user, token
