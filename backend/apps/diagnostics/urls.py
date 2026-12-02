from rest_framework.routers import SimpleRouter

from .views import DiagnosticPhotoViewSet, DiagnosticViewSet, InspectionTemplateViewSet

app_name = "diagnostics"

router = SimpleRouter()
router.register("diagnostics", DiagnosticViewSet, basename="diagnostic")
router.register("diagnostic-photos", DiagnosticPhotoViewSet, basename="photo")
router.register("inspection-templates", InspectionTemplateViewSet, basename="template")

urlpatterns = router.urls
