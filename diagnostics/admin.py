"""Django admin configuration for the Diagnostics app."""

from django.contrib import admin
from .models import DiagnosticRule, FaultEvent, Alarm


@admin.register(DiagnosticRule)
class DiagnosticRuleAdmin(admin.ModelAdmin):
    list_display = ('name', 'rule_code', 'rule_type', 'severity', 'is_enabled')
    list_filter = ('rule_type', 'severity', 'is_enabled')
    search_fields = ('name', 'rule_code')


@admin.register(FaultEvent)
class FaultEventAdmin(admin.ModelAdmin):
    list_display = ('fault_type', 'severity', 'session', 'cycle_number',
                    'resolved', 'timestamp')
    list_filter = ('severity', 'fault_type', 'resolved')
    search_fields = ('description',)


@admin.register(Alarm)
class AlarmAdmin(admin.ModelAdmin):
    list_display = ('message', 'alarm_type', 'is_active', 'acknowledged', 'created_at')
    list_filter = ('alarm_type', 'is_active', 'acknowledged')
