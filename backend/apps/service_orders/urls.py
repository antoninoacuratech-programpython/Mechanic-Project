from rest_framework.routers import SimpleRouter

from .views import (
    CatalogItemViewSet,
    PartRequestViewSet,
    QuoteViewSet,
    ReceptionPhotoViewSet,
    ServiceCategoryViewSet,
    ServiceOrderViewSet,
    TaskViewSet,
)

app_name = "service_orders"

router = SimpleRouter()
router.register("service-categories", ServiceCategoryViewSet, basename="category")
router.register("service-items", CatalogItemViewSet, basename="catalog-item")
router.register("quotes", QuoteViewSet, basename="quote")
router.register("service-orders", ServiceOrderViewSet, basename="order")
router.register("reception-photos", ReceptionPhotoViewSet, basename="reception-photo")
router.register("tasks", TaskViewSet, basename="task")
router.register("part-requests", PartRequestViewSet, basename="part-request")

urlpatterns = router.urls
