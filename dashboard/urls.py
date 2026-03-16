"""URL routes for the Dashboard (HTML pages)."""

from django.urls import path
from . import views

app_name = 'dashboard'
urlpatterns = [
    path('', views.index, name='index'),
    path('simulation/', views.simulation_view, name='simulation'),
    path('faults/', views.faults_view, name='faults'),
    path('logs/', views.logs_view, name='logs'),
    path('diagnostics/', views.diagnostics_view, name='diagnostics'),
    path('session/<int:session_id>/', views.session_detail, name='session_detail'),
]
