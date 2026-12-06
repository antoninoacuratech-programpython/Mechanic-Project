from rest_framework.routers import SimpleRouter

from .views import CompensationViewSet

app_name = "hr"

router = SimpleRouter()
router.register("hr/compensations", CompensationViewSet, basename="compensation")

urlpatterns = router.urls
