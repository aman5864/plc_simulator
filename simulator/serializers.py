"""DRF serializers for the Simulator app."""

from rest_framework import serializers
from .models import SimulationSession, FaultScenario, ActiveFault, SystemStateLog


class SimulationSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulationSession
        fields = '__all__'


class SimulationSessionCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulationSession
        fields = ['name', 'description', 'scan_cycle_ms']


class FaultScenarioSerializer(serializers.ModelSerializer):
    fault_type_display = serializers.CharField(
        source='get_fault_type_display', read_only=True,
    )

    class Meta:
        model = FaultScenario
        fields = '__all__'


class ActiveFaultSerializer(serializers.ModelSerializer):
    scenario_name = serializers.CharField(source='scenario.name', read_only=True)
    fault_type = serializers.CharField(source='scenario.fault_type', read_only=True)

    class Meta:
        model = ActiveFault
        fields = '__all__'


class SystemStateLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemStateLog
        fields = '__all__'
