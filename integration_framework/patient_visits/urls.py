from django.urls import path
from . import views

urlpatterns = [
    path('data-by-direction', views.data_by_direction),
    path('n3-data-by-direction', views.n3_data_by_direction),
    path('result-sent-rmis-direction', views.result_rmis_sent_direction),
    path('result-n3-direction', views.result_n3_sent_direction),
]
