from django.urls import path
from rest_framework.routers import SimpleRouter

from .team_views import TeamMemberViewSet
from .views import (
    ChangePasswordView,
    ForgotPasswordView,
    LoginView,
    LogoutView,
    MeView,
    RefreshView,
    ResetPasswordView,
)

app_name = "accounts"

router = SimpleRouter()
router.register("users", TeamMemberViewSet, basename="member")

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/password/forgot/", ForgotPasswordView.as_view(), name="auth-password-forgot"),
    path("auth/password/reset/", ResetPasswordView.as_view(), name="auth-password-reset"),
    path("auth/password/change/", ChangePasswordView.as_view(), name="auth-password-change"),
    *router.urls,
]
