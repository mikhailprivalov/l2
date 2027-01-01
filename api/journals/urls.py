from django.urls import path

from . import views

urlpatterns = [
    path('list', views.encounter_list),
    path('suggestions', views.encounter_suggestions),
    path('create', views.encounter_create),
    path('create-from-card', views.encounter_create_from_card),
    path('update', views.encounter_update),
    path('delete', views.encounter_delete),
]
