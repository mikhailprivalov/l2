from django.urls import path

from . import views
from . import xray

urlpatterns = [
    path('list', views.encounter_list),
    path('suggestions', views.encounter_suggestions),
    path('create', views.encounter_create),
    path('create-from-card', views.encounter_create_from_card),
    path('update', views.encounter_update),
    path('delete', views.encounter_delete),
    path('xray/list', xray.xray_list),
    path('xray/save', xray.xray_save),
]
