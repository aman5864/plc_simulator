"""
Management command to seed the database with predefined fault scenarios
and diagnostic rules.
"""

from django.core.management.base import BaseCommand
from simulator.models import FaultScenario
from diagnostics.models import DiagnosticRule


class Command(BaseCommand):
    help = 'Seed the database with predefined fault scenarios and diagnostic rules'

    def handle(self, *args, **options):
        self._seed_fault_scenarios()
        self._seed_diagnostic_rules()
        self.stdout.write(self.style.SUCCESS('Database seeded successfully.'))

    def _seed_fault_scenarios(self):
        scenarios = [
            {
                'name': 'Product Sensor Stuck ON',
                'fault_type': 'sensor_stuck_on',
                'severity': 'medium',
                'description': 'Product sensor permanently reads TRUE regardless of actual product presence.',
                'parameters': {'target': 'I0.0'},
                'impact_description': 'Conveyor logic malfunction – continuous false product detections, reject actuator may fire repeatedly.',
            },
            {
                'name': 'Product Sensor Stuck OFF',
                'fault_type': 'sensor_stuck_off',
                'severity': 'high',
                'description': 'Product sensor permanently reads FALSE – no products detected.',
                'parameters': {'target': 'I0.0'},
                'impact_description': 'Products pass through undetected. Defective products are never rejected.',
            },
            {
                'name': 'Sensor Intermittent Failure',
                'fault_type': 'sensor_intermittent',
                'severity': 'medium',
                'description': 'Product sensor randomly toggles with 30% probability per cycle.',
                'parameters': {'target': 'I0.0', 'frequency': 0.3},
                'impact_description': 'Erratic product detection causing unreliable reject decisions.',
            },
            {
                'name': 'Timing Delay (1s)',
                'fault_type': 'timing_delay',
                'severity': 'medium',
                'description': 'Adds 1000 ms delay to the reject timer, causing late actuator activation.',
                'parameters': {'delay_ms': 1000},
                'impact_description': 'Reject actuator fires too late – defective products may pass the reject point.',
            },
            {
                'name': 'Reject Actuator Failure',
                'fault_type': 'actuator_failure',
                'severity': 'critical',
                'description': 'Reject actuator fails to activate – output Q0.1 forced OFF.',
                'parameters': {'target': 'Q0.1'},
                'impact_description': 'Defective products are never removed from the conveyor line.',
            },
            {
                'name': 'Communication Loss',
                'fault_type': 'communication_loss',
                'severity': 'critical',
                'description': 'Simulates loss of communication between PLC and I/O modules. All inputs forced FALSE.',
                'parameters': {},
                'impact_description': 'System stops responding – safety sensor shows unsafe state, conveyor halts.',
            },
            {
                'name': 'Logic Error',
                'fault_type': 'logic_error',
                'severity': 'high',
                'description': 'Incorrect PLC logic path: reject command is inverted.',
                'parameters': {},
                'impact_description': 'Wrong system behavior – good products are rejected, defective products pass.',
            },
            {
                'name': 'Safety Sensor Failure',
                'fault_type': 'safety_failure',
                'severity': 'critical',
                'description': 'Safety sensor reports unsafe condition (I0.1 = FALSE).',
                'parameters': {},
                'impact_description': 'Emergency stop triggered – conveyor halts immediately.',
            },
            {
                'name': 'Motor Fault',
                'fault_type': 'motor_fault',
                'severity': 'critical',
                'description': 'Conveyor motor fails – no feedback and motor cannot run.',
                'parameters': {},
                'impact_description': 'Conveyor belt stops moving. No products are processed.',
            },
            {
                'name': 'Speed Deviation (+50%)',
                'fault_type': 'speed_deviation',
                'severity': 'medium',
                'description': 'Conveyor speed deviates 50% above setpoint.',
                'parameters': {'deviation_percent': 50},
                'impact_description': 'Products move faster than expected – timing-based logic may fail.',
            },
        ]

        created = 0
        for s in scenarios:
            _, was_created = FaultScenario.objects.get_or_create(
                fault_type=s['fault_type'],
                name=s['name'],
                defaults={
                    'severity': s['severity'],
                    'description': s['description'],
                    'parameters': s['parameters'],
                    'impact_description': s['impact_description'],
                    'is_predefined': True,
                },
            )
            if was_created:
                created += 1

        self.stdout.write(f'  Fault scenarios: {created} created, {len(scenarios) - created} already existed.')

    def _seed_diagnostic_rules(self):
        rules = [
            {
                'rule_code': 'DIAG_SENSOR_ON',
                'name': 'Sensor Stuck ON Detection',
                'description': 'Detects when the product sensor is continuously ON for more than 20 scan cycles.',
                'rule_type': 'threshold',
                'severity': 'warning',
                'condition_config': {'input': 'I0.0', 'max_continuous_cycles': 20},
            },
            {
                'rule_code': 'DIAG_SENSOR_OFF',
                'name': 'Sensor Stuck OFF Detection',
                'description': 'Detects when the product sensor has not triggered for 100+ cycles while conveyor is running.',
                'rule_type': 'threshold',
                'severity': 'warning',
                'condition_config': {'input': 'I0.0', 'max_off_cycles': 100},
            },
            {
                'rule_code': 'DIAG_ACTUATOR',
                'name': 'Actuator Failure Detection',
                'description': 'Detects when the reject actuator fails to activate within expected time after reject command.',
                'rule_type': 'timing',
                'severity': 'critical',
                'condition_config': {'marker': 'M0.1', 'output': 'Q0.1', 'max_delay_cycles': 10},
            },
            {
                'rule_code': 'DIAG_MOTOR',
                'name': 'Motor Fault Detection',
                'description': 'Detects motor enable/feedback mismatch persisting for more than 6 cycles.',
                'rule_type': 'state',
                'severity': 'critical',
                'condition_config': {'output': 'Q0.0', 'input': 'I0.2', 'max_mismatch_cycles': 6},
            },
            {
                'rule_code': 'DIAG_SAFETY',
                'name': 'Safety Fault Detection',
                'description': 'Detects when the safety sensor indicates an unsafe condition.',
                'rule_type': 'state',
                'severity': 'emergency',
                'condition_config': {'input': 'I0.1', 'expected_value': True},
            },
            {
                'rule_code': 'DIAG_COMM',
                'name': 'Communication Loss Detection',
                'description': 'Detects when all PLC inputs simultaneously read FALSE, indicating I/O communication failure.',
                'rule_type': 'state',
                'severity': 'emergency',
                'condition_config': {'all_inputs_false': True},
            },
            {
                'rule_code': 'DIAG_TIMING',
                'name': 'Timing Anomaly Detection',
                'description': 'Detects when timer presets deviate from expected values.',
                'rule_type': 'timing',
                'severity': 'warning',
                'condition_config': {'timer': 'T1', 'expected_preset_ms': 2000},
            },
            {
                'rule_code': 'DIAG_STATE',
                'name': 'Impossible State Detection',
                'description': 'Detects physically impossible states such as motor feedback ON while motor enable is OFF.',
                'rule_type': 'state',
                'severity': 'critical',
                'condition_config': {'check': 'motor_feedback_without_enable'},
            },
        ]

        created = 0
        for r in rules:
            _, was_created = DiagnosticRule.objects.get_or_create(
                rule_code=r['rule_code'],
                defaults={
                    'name': r['name'],
                    'description': r['description'],
                    'rule_type': r['rule_type'],
                    'severity': r['severity'],
                    'condition_config': r['condition_config'],
                    'is_enabled': True,
                },
            )
            if was_created:
                created += 1

        self.stdout.write(f'  Diagnostic rules: {created} created, {len(rules) - created} already existed.')
