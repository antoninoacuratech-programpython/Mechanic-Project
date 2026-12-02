from django.urls import path
from rest_framework.routers import SimpleRouter

from .company_views import CompanySubscriptionView, CompanyView
from .views import MemberWorkshopsView, WorkshopViewSet

app_name = "workshops"

router = SimpleRouter()
router.register("workshops", WorkshopViewSet, basename="workshop")

urlpatterns = [
    path("tenant/", CompanyView.as_view(), name="company"),
    path("tenant/subscription/", CompanySubscriptionView.as_view(), name="company-subscription"),
    path(
        "users/<uuid:membership_id>/workshops/",
        MemberWorkshopsView.as_view(),
        name="member-workshops",
    ),
    *router.urls,
]
