"""Optional URL configuration for installations using the two area pages."""

from django.urls import include, path

from laboratory import urls as original

urlpatterns = [path('api/request-areas/', include('api.request_areas.urls')), *original.urlpatterns]
handler404 = original.handler404
if hasattr(original, 'handler500'):
    handler500 = original.handler500
