from django.urls import path

from .views import LivenessView, ReadinessView

app_name = "core"

urlpatterns = [
    path("live/", LivenessView.as_view(), name="health-live"),
    path("ready/", ReadinessView.as_view(), name="health-ready"),
]
