"""
Models for the PLC Simulator application.
Represents simulation sessions, fault scenarios, and system state logging.
"""

from django.db import models
from django.utils import timezone


class SimulationSession(models.Model):
    """Represents a PLC simulation session."""

    STATUS_CHOICES = [
        ('idle', 'Idle'),
        ('running', 'Running'),
        ('paused', 'Paused'),
        ('stopped', 'Stopped'),
        ('error', 'Error'),
    ]

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='idle')
    scan_cycle_ms = models.IntegerField(
        default=500,
        help_text='PLC scan cycle time in milliseconds',
    )
    total_cycles = models.IntegerField(default=0)
    products_processed = models.IntegerField(default=0)
    products_rejected = models.IntegerField(default=0)
    faults_detected = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    started_at = models.DateTimeField(null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"


class FaultScenario(models.Model):
    """Predefined fault scenarios that can be injected into a simulation."""

    FAULT_TYPE_CHOICES = [
        ('sensor_stuck_on', 'Sensor Stuck ON'),
        ('sensor_stuck_off', 'Sensor Stuck OFF'),
        ('sensor_intermittent', 'Sensor Intermittent'),
        ('timing_delay', 'Timing Delay'),
        ('actuator_failure', 'Actuator Failure'),
        ('communication_loss', 'Communication Loss'),
        ('logic_error', 'Logic Error'),
        ('safety_failure', 'Safety Sensor Failure'),
        ('motor_fault', 'Motor Fault'),
        ('speed_deviation', 'Speed Deviation'),
    ]

    SEVERITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]

    name = models.CharField(max_length=200)
    fault_type = models.CharField(max_length=50, choices=FAULT_TYPE_CHOICES)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='medium')
    description = models.TextField()
    parameters = models.JSONField(default=dict, blank=True)
    impact_description = models.TextField(blank=True, default='')
    is_predefined = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['fault_type', 'name']

    def __str__(self):
        return f"{self.name} ({self.get_fault_type_display()})"


class ActiveFault(models.Model):
    """Tracks currently active (injected) faults in a simulation session."""

    session = models.ForeignKey(
        SimulationSession,
        on_delete=models.CASCADE,
        related_name='active_faults',
    )
    scenario = models.ForeignKey(
        FaultScenario,
        on_delete=models.CASCADE,
    )
    injected_at = models.DateTimeField(auto_now_add=True)
    injected_at_cycle = models.IntegerField(default=0)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_at_cycle = models.IntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-injected_at']

    def __str__(self):
        status = "Active" if self.is_active else "Resolved"
        return f"{self.scenario.name} - {status}"


class SystemStateLog(models.Model):
    """Periodic snapshot of the full system state for historical analysis."""

    session = models.ForeignKey(
        SimulationSession,
        on_delete=models.CASCADE,
        related_name='state_logs',
    )
    timestamp = models.DateTimeField(default=timezone.now)
    cycle_number = models.IntegerField()

    # Inputs (Sensors → PLC)
    product_sensor = models.BooleanField(default=False)
    safety_sensor = models.BooleanField(default=True)
    motor_feedback = models.BooleanField(default=False)

    # Outputs (PLC → Actuators)
    motor_enable = models.BooleanField(default=False)
    reject_actuator = models.BooleanField(default=False)
    warning_light = models.BooleanField(default=False)
    fault_light = models.BooleanField(default=False)

    # Process values
    conveyor_speed = models.FloatField(default=0.0)
    product_count = models.IntegerField(default=0)
    reject_count = models.IntegerField(default=0)

    # Internal markers
    product_detected = models.BooleanField(default=False)
    reject_in_progress = models.BooleanField(default=False)
    system_fault = models.BooleanField(default=False)
    system_running = models.BooleanField(default=False)

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['session', 'cycle_number']),
            models.Index(fields=['session', 'timestamp']),
        ]

    def __str__(self):
        return f"Session {self.session_id} - Cycle {self.cycle_number}"
