from rest_framework.routers import SimpleRouter

from .views import AppointmentViewSet

app_name = "appointments"

router = SimpleRouter()
router.register("appointments", AppointmentViewSet, basename="appointment")

urlpatterns = router.urls
