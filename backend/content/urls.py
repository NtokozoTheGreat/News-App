from django.urls import path
from . import views

urlpatterns = [
    path("regions/", views.region_selection, name="region_selection"),
    path("articles/create/", views.article_create, name="article_create"),
    path("articles/<int:article_id>/edit/", views.article_edit, name="article_edit"),
    path("articles/<int:article_id>/submit/", views.article_submit, name="article_submit"),
    path("articles/<int:article_id>/assign-editor/", views.article_assign_editor, name="article_assign_editor"),
]
