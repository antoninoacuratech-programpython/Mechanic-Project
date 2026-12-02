
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import models
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from rest_framework_simplejwt.utils import datetime_from_epoch

from .models import Membership, User

CLAIM_MEMBERSHIP = "mid"
CLAIM_TOKEN_VERSION = "tv"  
CLAIM_CLIENT = "cl"


class ClientType(models.TextChoices):
    WEB = "web", "Web (refresh em cookie HttpOnly)"
    MOBILE = "mobile", "Mobile (refresh no corpo, guardado no SecureStore)"


@dataclass(frozen=True)
class IssuedTokens:
    refresh: RefreshToken
    access: AccessToken
    client: str

    @property
    def refresh_lifetime_seconds(self) -> int:
        return int(self.refresh["exp"]) - int(self.refresh["iat"])


def issue_tokens(user: User, membership: Membership | None, client: str) -> IssuedTokens:
    refresh = RefreshToken.for_user(user)  # regista OutstandingToken (blacklist)
    refresh[CLAIM_TOKEN_VERSION] = user.token_version
    refresh[CLAIM_MEMBERSHIP] = str(membership.id) if membership else None
    refresh[CLAIM_CLIENT] = client

    if client == ClientType.MOBILE:
        refresh.set_exp(lifetime=timedelta(days=settings.JWT_REFRESH_DAYS_MOBILE))
        # Mantém o registo da blacklist coerente com a nova expiração.
        OutstandingToken.objects.filter(jti=refresh["jti"]).update(
            expires_at=datetime_from_epoch(refresh["exp"])
        )

    # O access token herda as claims personalizadas do refresh.
    return IssuedTokens(refresh=refresh, access=refresh.access_token, client=client)
