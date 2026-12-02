from django.urls import path

from .views import OficinaView, PanelView

urlpatterns = [
    path("oficina/", OficinaView.as_view(), name="oficina"),
    path("painel/<str:panel>/", PanelView.as_view(), name="panel"),
]
