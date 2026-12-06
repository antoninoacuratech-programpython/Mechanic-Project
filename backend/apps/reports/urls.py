from rest_framework.routers import SimpleRouter

from .views import AuditLogViewSet, ReportViewSet

app_name = "reports"

router = SimpleRouter()
router.register("reports", ReportViewSet, basename="report")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")

urlpatterns = router.urls
