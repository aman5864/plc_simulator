"""URL configuration for plc_platform project."""

from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('dashboard.urls')),
    path('api/simulator/', include('simulator.urls')),
    path('api/diagnostics/', include('diagnostics.urls')),
]
