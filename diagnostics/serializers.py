"""DRF serializers for the Diagnostics app."""

from rest_framework import serializers
from .models import DiagnosticRule, FaultEvent, Alarm


class DiagnosticRuleSerializer(serializers.ModelSerializer):
    rule_type_display = serializers.CharField(
        source='get_rule_type_display', read_only=True,
    )
    severity_display = serializers.CharField(
        source='get_severity_display', read_only=True,
    )

    class Meta:
        model = DiagnosticRule
        fields = '__all__'


class FaultEventSerializer(serializers.ModelSerializer):
    severity_display = serializers.CharField(
        source='get_severity_display', read_only=True,
    )
    rule_name = serializers.CharField(source='rule.name', read_only=True, default=None)

    class Meta:
        model = FaultEvent
        fields = '__all__'


class AlarmSerializer(serializers.ModelSerializer):
    fault_type = serializers.CharField(source='event.fault_type', read_only=True)

    class Meta:
        model = Alarm
        fields = '__all__'
