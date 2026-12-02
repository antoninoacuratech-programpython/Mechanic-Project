"""Rotas raiz. Cada aplicação regista as suas rotas em `apps/<app>/urls.py`."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.accounts.admin_login import protect_admin_login

# O login do admin usa o mesmo bloqueio por tentativas falhadas que a API.
protect_admin_login(admin.site)

urlpatterns = [
    path(getattr(settings, "DJANGO_ADMIN_URL", "admin/"), admin.site.urls),
    path("api/health/", include("apps.core.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.customers.urls")),
    path("api/v1/", include("apps.vehicles.urls")),
    path("api/v1/", include("apps.mechanics.urls")),
    path("api/v1/", include("apps.appointments.urls")),
    path("api/v1/", include("apps.diagnostics.urls")),
    path("api/v1/", include("apps.service_orders.urls")),
    path("api/v1/", include("apps.inventory.urls")),
    path("api/v1/", include("apps.dashboard.urls")),
]

# Rotas /api/ inexistentes e erros internos devolvem o formato JSON da API.
handler404 = "apps.core.exceptions.api_aware_not_found"
handler500 = "apps.core.exceptions.api_aware_server_error"
