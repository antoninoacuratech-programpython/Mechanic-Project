from rest_framework.routers import SimpleRouter

from .views import CustomerContactViewSet, CustomerViewSet

app_name = "customers"

router = SimpleRouter()
router.register("customers", CustomerViewSet, basename="customer")
router.register("customer-contacts", CustomerContactViewSet, basename="contact")

urlpatterns = router.urls
