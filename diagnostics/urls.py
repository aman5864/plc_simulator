"""URL routes for the Diagnostics API."""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'rules', views.DiagnosticRuleViewSet)
router.register(r'events', views.FaultEventViewSet, basename='faultevent')
router.register(r'alarms', views.AlarmViewSet, basename='alarm')

app_name = 'diagnostics'
urlpatterns = [
    path('', include(router.urls)),
    path('rules/<int:rule_id>/toggle/', views.toggle_rule, name='toggle_rule'),
    path('events/<int:event_id>/resolve/', views.resolve_fault_event, name='resolve_event'),
    path('alarms/<int:alarm_id>/acknowledge/', views.acknowledge_alarm, name='ack_alarm'),
    path('alarms/acknowledge-all/', views.acknowledge_all_alarms, name='ack_all'),
    path('export-csv/', views.export_faults_csv, name='export_csv'),
    path('stats/', views.fault_stats, name='stats'),
]
