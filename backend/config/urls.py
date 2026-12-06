"""Rotas raiz. Cada aplicação regista as suas rotas em `apps/<app>/urls.py`."""

import re

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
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
    path("api/v1/", include("apps.purchasing.urls")),
    path("api/v1/", include("apps.billing.urls")),
    path("api/v1/", include("apps.hr.urls")),
    path("api/v1/", include("apps.reports.urls")),
    path("api/v1/", include("apps.dashboard.urls")),
]

if settings.FRONTEND_DIST:
    # Aplicação Web (SPA): qualquer rota que não seja da API, do admin ou de
    # ficheiros devolve o index.html e o expo-router trata do resto no browser.
    from django.views.decorators.cache import never_cache

    from apps.core.views import frontend_index

    _admin = getattr(settings, "DJANGO_ADMIN_URL", "admin/")
    urlpatterns.append(
        re_path(
            rf"^(?!api/|static/|media/|{re.escape(_admin)}).*$",
            never_cache(frontend_index),
            name="frontend",
        )
    )

# Rotas /api/ inexistentes e erros internos devolvem o formato JSON da API.
handler404 = "apps.core.exceptions.api_aware_not_found"
handler500 = "apps.core.exceptions.api_aware_server_error"
