"""
Models for the PLC Diagnostics application.
Represents diagnostic rules, fault events, and alarm management.
"""

from django.db import models
from django.utils import timezone


class DiagnosticRule(models.Model):
    """Defines a diagnostic rule for automated fault detection."""

    SEVERITY_CHOICES = [
        ('info', 'Information'),
        ('warning', 'Warning'),
        ('critical', 'Critical'),
        ('emergency', 'Emergency'),
    ]

    RULE_TYPE_CHOICES = [
        ('timing', 'Timing Check'),
        ('state', 'State Consistency'),
        ('threshold', 'Threshold Check'),
        ('sequence', 'Sequence Check'),
        ('watchdog', 'Watchdog Timer'),
    ]

    name = models.CharField(max_length=200)
    rule_code = models.CharField(max_length=50, unique=True)
    description = models.TextField()
    rule_type = models.CharField(max_length=50, choices=RULE_TYPE_CHOICES)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES)
    condition_config = models.JSONField(default=dict, blank=True)
    is_enabled = models.BooleanField(default=True)
    check_interval_cycles = models.IntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['severity', 'name']

    def __str__(self):
        return f"{self.name} ({self.get_severity_display()})"


class FaultEvent(models.Model):
    """Records a detected fault event with full context."""

    SEVERITY_CHOICES = [
        ('info', 'Information'),
        ('warning', 'Warning'),
        ('critical', 'Critical'),
        ('emergency', 'Emergency'),
    ]

    session = models.ForeignKey(
        'simulator.SimulationSession',
        on_delete=models.CASCADE,
        related_name='fault_events',
    )
    rule = models.ForeignKey(
        DiagnosticRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='events',
    )
    fault_type = models.CharField(max_length=100)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES)
    timestamp = models.DateTimeField(default=timezone.now)
    cycle_number = models.IntegerField()
    description = models.TextField()
    system_state = models.JSONField(default=dict)
    plc_variables = models.JSONField(default=dict)
    resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['session', 'timestamp']),
            models.Index(fields=['fault_type']),
            models.Index(fields=['severity']),
        ]

    def __str__(self):
        return f"{self.fault_type} - {self.get_severity_display()} @ cycle {self.cycle_number}"


class Alarm(models.Model):
    """Active alarm entries for the monitoring dashboard."""

    ALARM_TYPE_CHOICES = [
        ('fault', 'Fault Alarm'),
        ('warning', 'Warning'),
        ('info', 'Information'),
    ]

    event = models.ForeignKey(
        FaultEvent,
        on_delete=models.CASCADE,
        related_name='alarms',
    )
    alarm_type = models.CharField(max_length=20, choices=ALARM_TYPE_CHOICES)
    message = models.CharField(max_length=500)
    is_active = models.BooleanField(default=True)
    acknowledged = models.BooleanField(default=False)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.CharField(max_length=100, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        status = "Active" if self.is_active else "Cleared"
        return f"{self.message[:60]} ({status})"
