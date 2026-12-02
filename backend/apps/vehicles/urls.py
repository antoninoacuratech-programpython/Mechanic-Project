from rest_framework.routers import SimpleRouter

from .views import VehicleViewSet

app_name = "vehicles"

router = SimpleRouter()
router.register("vehicles", VehicleViewSet, basename="vehicle")

urlpatterns = router.urls
