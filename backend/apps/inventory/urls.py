from rest_framework.routers import SimpleRouter

from .views import (
    PartCategoryViewSet,
    PartViewSet,
    StockCountViewSet,
    StockLevelViewSet,
    StockMovementViewSet,
    ToolViewSet,
)

app_name = "inventory"

router = SimpleRouter()
router.register("part-categories", PartCategoryViewSet, basename="part-category")
router.register("parts", PartViewSet, basename="part")
router.register("stock-levels", StockLevelViewSet, basename="level")
router.register("stock-movements", StockMovementViewSet, basename="movement")
router.register("stock-counts", StockCountViewSet, basename="count")
router.register("tools", ToolViewSet, basename="tool")

urlpatterns = router.urls
