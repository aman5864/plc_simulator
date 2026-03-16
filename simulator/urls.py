"""URL routes for the Simulator API."""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'sessions', views.SimulationSessionViewSet)
router.register(r'fault-scenarios', views.FaultScenarioViewSet)

app_name = 'simulator'
urlpatterns = [
    path('', include(router.urls)),
    # Simulation control
    path('sessions/<int:session_id>/start/', views.start_simulation, name='start'),
    path('sessions/<int:session_id>/stop/', views.stop_simulation, name='stop'),
    path('sessions/<int:session_id>/pause/', views.pause_simulation, name='pause'),
    path('sessions/<int:session_id>/resume/', views.resume_simulation, name='resume'),
    path('sessions/<int:session_id>/reset/', views.reset_simulation, name='reset'),
    # Fault injection
    path('sessions/<int:session_id>/inject/', views.inject_fault, name='inject_fault'),
    path('sessions/<int:session_id>/clear-fault/', views.clear_fault, name='clear_fault'),
    # State
    path('sessions/<int:session_id>/state/', views.simulation_state, name='state'),
    path('sessions/<int:session_id>/active-faults/', views.active_faults_list, name='active_faults'),
    path('sessions/<int:session_id>/history/', views.state_history, name='history'),
    path('sessions/<int:session_id>/export-csv/', views.export_state_csv, name='export_csv'),
    # Dashboard
    path('dashboard-summary/', views.dashboard_summary, name='dashboard_summary'),
]
