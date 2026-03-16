"""Django admin configuration for the Simulator app."""

from django.contrib import admin
from .models import SimulationSession, FaultScenario, ActiveFault, SystemStateLog


@admin.register(SimulationSession)
class SimulationSessionAdmin(admin.ModelAdmin):
    list_display = ('name', 'status', 'total_cycles', 'products_processed',
                    'faults_detected', 'created_at')
    list_filter = ('status',)
    search_fields = ('name',)


@admin.register(FaultScenario)
class FaultScenarioAdmin(admin.ModelAdmin):
    list_display = ('name', 'fault_type', 'severity', 'is_predefined')
    list_filter = ('fault_type', 'severity', 'is_predefined')
    search_fields = ('name',)


@admin.register(ActiveFault)
class ActiveFaultAdmin(admin.ModelAdmin):
    list_display = ('scenario', 'session', 'is_active', 'injected_at')
    list_filter = ('is_active',)


@admin.register(SystemStateLog)
class SystemStateLogAdmin(admin.ModelAdmin):
    list_display = ('session', 'cycle_number', 'product_sensor', 'motor_enable',
                    'reject_actuator', 'system_fault', 'timestamp')
    list_filter = ('system_fault', 'system_running')
