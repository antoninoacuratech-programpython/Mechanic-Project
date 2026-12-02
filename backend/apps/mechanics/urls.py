from rest_framework.routers import SimpleRouter

from .views import AbsenceViewSet, MechanicViewSet, SpecialtyViewSet

app_name = "mechanics"

router = SimpleRouter()
router.register("mechanics", MechanicViewSet, basename="mechanic")
router.register("mechanic-absences", AbsenceViewSet, basename="absence")
router.register("specialties", SpecialtyViewSet, basename="specialty")

urlpatterns = router.urls
