from django.urls import path

from . import views

urlpatterns = [
    path('catalog', views.catalog),
    path('by-status', views.by_status),
    path('by-number', views.by_number),
]
