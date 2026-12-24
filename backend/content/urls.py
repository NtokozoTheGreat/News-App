from django.urls import path
from . import views

urlpatterns = [
    path("regions/", views.region_selection, name="region_selection"),
]
