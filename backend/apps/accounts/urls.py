from django.urls import path
from rest_framework.routers import SimpleRouter

from .team_views import InvitationViewSet, PlatformOwnerInviteView, TeamMemberViewSet
from .views import (
    AcceptInvitationView,
    ChangePasswordView,
    ForgotPasswordView,
    InvitationPreviewView,
    LoginView,
    LogoutView,
    MeView,
    RefreshView,
    ResetPasswordView,
    SelectTenantView,
)

app_name = "accounts"

router = SimpleRouter()
router.register("users", TeamMemberViewSet, basename="member")
router.register("invitations", InvitationViewSet, basename="invitation")

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("auth/select-tenant/", SelectTenantView.as_view(), name="auth-select-tenant"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/password/forgot/", ForgotPasswordView.as_view(), name="auth-password-forgot"),
    path("auth/password/reset/", ResetPasswordView.as_view(), name="auth-password-reset"),
    path("auth/password/change/", ChangePasswordView.as_view(), name="auth-password-change"),
    path(
        "auth/invitations/preview/", InvitationPreviewView.as_view(), name="auth-invitation-preview"
    ),
    path("auth/invitations/accept/", AcceptInvitationView.as_view(), name="auth-invitation-accept"),
    path(
        "platform/tenants/<uuid:tenant_id>/invite-owner/",
        PlatformOwnerInviteView.as_view(),
        name="platform-invite-owner",
    ),
    *router.urls,
]
