from rest_framework.routers import SimpleRouter

from .views import PurchaseOrderViewSet, SupplierViewSet

app_name = "purchasing"

router = SimpleRouter()
router.register("suppliers", SupplierViewSet, basename="supplier")
router.register("purchase-orders", PurchaseOrderViewSet, basename="purchase-order")

urlpatterns = router.urls
