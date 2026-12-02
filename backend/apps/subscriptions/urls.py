from rest_framework.routers import SimpleRouter

from .views import PlanViewSet, PlatformTenantViewSet

app_name = "platform"

router = SimpleRouter()
router.register("platform/plans", PlanViewSet, basename="plan")
router.register("platform/tenants", PlatformTenantViewSet, basename="tenant")

urlpatterns = router.urls
