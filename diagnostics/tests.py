"""Tests for the Diagnostics app."""

from django.test import TestCase
from diagnostics.models import DiagnosticRule, FaultEvent, Alarm
from diagnostics.detector import DiagnosticDetector
from simulator.models import SimulationSession


class DiagnosticRuleTest(TestCase):
    def test_create_rule(self):
        rule = DiagnosticRule.objects.create(
            name='Test Rule',
            rule_code='TEST_RULE',
            description='A test diagnostic rule',
            rule_type='state',
            severity='warning',
        )
        self.assertTrue(rule.is_enabled)
        self.assertEqual(str(rule), 'Test Rule (Warning)')


class DiagnosticDetectorTest(TestCase):
    def setUp(self):
        self.session = SimulationSession.objects.create(name='Detector Test')
        self.detector = DiagnosticDetector(self.session.id)

    def _make_state(self, **overrides):
        state = {
            'cycle_number': 1,
            'inputs': {'I0.0': False, 'I0.1': True, 'I0.2': True, 'I0.3': True, 'I0.4': False},
            'outputs': {'Q0.0': True, 'Q0.1': False, 'Q0.2': False, 'Q0.3': False},
            'markers': {'M0.0': False, 'M0.1': False, 'M0.2': False, 'M0.3': True, 'M0.4': False, 'M0.5': False},
            'timers': {
                'T1': {'running': False, 'elapsed_ms': 0, 'preset_ms': 2000, 'done': False},
                'T2': {'running': False, 'elapsed_ms': 0, 'preset_ms': 500, 'done': False},
                'T3': {'running': False, 'elapsed_ms': 0, 'preset_ms': 10000, 'done': False},
                'T4': {'running': False, 'elapsed_ms': 0, 'preset_ms': 3000, 'done': False},
            },
            'counters': {'C1': 0, 'C2': 0, 'C3': 0},
            'analogs': {'MW10': 75, 'MW12': 75},
            'process': {'conveyor_running': True, 'conveyor_speed': 37.5, 'products': [],
                        'total_products': 0, 'total_rejected': 0, 'total_passed': 0},
            'active_faults': [],
            'system_running': True,
            'system_fault': False,
        }
        for key, val in overrides.items():
            if isinstance(val, dict) and key in state and isinstance(state[key], dict):
                state[key].update(val)
            else:
                state[key] = val
        return state

    def test_safety_fault_detection(self):
        state = self._make_state(inputs={'I0.1': False})
        events = self.detector.check(state, [state])
        fault_types = [e['fault_type'] for e in events]
        self.assertIn('Safety Fault', fault_types)

    def test_communication_loss_detection(self):
        state = self._make_state(
            inputs={'I0.0': False, 'I0.1': False, 'I0.2': False, 'I0.3': False, 'I0.4': False},
        )
        events = self.detector.check(state, [state])
        fault_types = [e['fault_type'] for e in events]
        self.assertIn('Communication Loss', fault_types)

    def test_timing_anomaly_detection(self):
        state = self._make_state(
            timers={'T1': {'running': False, 'elapsed_ms': 0, 'preset_ms': 3000, 'done': False}},
        )
        events = self.detector.check(state, [state])
        fault_types = [e['fault_type'] for e in events]
        self.assertIn('Timing Anomaly', fault_types)

    def test_no_false_positives_on_normal_state(self):
        state = self._make_state()
        events = self.detector.check(state, [state])
        self.assertEqual(len(events), 0)
