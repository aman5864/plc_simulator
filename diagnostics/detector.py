"""
Diagnostic Detector
Analyses real-time simulation state and detects fault conditions
according to pre-defined diagnostic rules.
"""

import logging
from django.utils import timezone
from django.db.models import F
from collections import deque

logger = logging.getLogger(__name__)


class DiagnosticDetector:
    """Stateful detector – register its ``check`` method as a callback on the engine."""

    def __init__(self, session_id):
        self.session_id = session_id
        self.detected_faults: set[str] = set()
        self.state_buffer: deque = deque(maxlen=100)

        # Cycle counters used for duration-based checks
        self.product_sensor_on_since = None
        self.product_sensor_off_since = None
        self.motor_mismatch_since = None
        self.reject_expected_since = None

    # ------------------------------------------------------------------
    # Main entry – called every scan cycle by the engine
    # ------------------------------------------------------------------
    def check(self, state: dict, history: list):
        self.state_buffer.append(state)
        events = []
        events += self._check_sensor_stuck_on(state)
        events += self._check_sensor_stuck_off(state)
        events += self._check_actuator_failure(state)
        events += self._check_motor_fault(state)
        events += self._check_safety_fault(state)
        events += self._check_communication_loss(state)
        events += self._check_timing_anomaly(state)
        events += self._check_impossible_states(state)
        for ev in events:
            self._save_fault_event(ev)
        return events

    # ------------------------------------------------------------------
    # Individual diagnostic checks
    # ------------------------------------------------------------------
    def _check_sensor_stuck_on(self, state):
        events = []
        if state['inputs']['I0.0']:
            if self.product_sensor_on_since is None:
                self.product_sensor_on_since = state['cycle_number']
            else:
                dur = state['cycle_number'] - self.product_sensor_on_since
                if dur > 20 and 'sensor_stuck_on' not in self.detected_faults:
                    self.detected_faults.add('sensor_stuck_on')
                    events.append(self._event(
                        'Sensor Stuck ON', 'warning', 'DIAG_SENSOR_ON', state,
                        f'Product sensor (I0.0) continuously ON for {dur} cycles.',
                    ))
        else:
            self.product_sensor_on_since = None
            self.detected_faults.discard('sensor_stuck_on')
        return events

    def _check_sensor_stuck_off(self, state):
        events = []
        if state['system_running'] and not state['inputs']['I0.0']:
            if self.product_sensor_off_since is None:
                self.product_sensor_off_since = state['cycle_number']
            else:
                dur = state['cycle_number'] - self.product_sensor_off_since
                if dur > 100 and 'sensor_stuck_off' not in self.detected_faults:
                    self.detected_faults.add('sensor_stuck_off')
                    events.append(self._event(
                        'Sensor Stuck OFF', 'warning', 'DIAG_SENSOR_OFF', state,
                        f'Product sensor (I0.0) not triggered for {dur} cycles while conveyor is running.',
                    ))
        else:
            self.product_sensor_off_since = None
            if state['inputs']['I0.0']:
                self.detected_faults.discard('sensor_stuck_off')
        return events

    def _check_actuator_failure(self, state):
        events = []
        if state['markers']['M0.1'] and not state['outputs']['Q0.1']:
            if self.reject_expected_since is None:
                self.reject_expected_since = state['cycle_number']
            else:
                dur = state['cycle_number'] - self.reject_expected_since
                if dur > 10 and 'actuator_failure' not in self.detected_faults:
                    self.detected_faults.add('actuator_failure')
                    events.append(self._event(
                        'Actuator Failure', 'critical', 'DIAG_ACTUATOR', state,
                        f'Reject actuator (Q0.1) failed to activate – reject command active for {dur} cycles.',
                    ))
        else:
            self.reject_expected_since = None
            if not state['markers']['M0.1']:
                self.detected_faults.discard('actuator_failure')
        return events

    def _check_motor_fault(self, state):
        events = []
        if state['outputs']['Q0.0'] and not state['inputs']['I0.2']:
            if self.motor_mismatch_since is None:
                self.motor_mismatch_since = state['cycle_number']
            else:
                dur = state['cycle_number'] - self.motor_mismatch_since
                if dur > 6 and 'motor_fault' not in self.detected_faults:
                    self.detected_faults.add('motor_fault')
                    events.append(self._event(
                        'Motor Fault', 'critical', 'DIAG_MOTOR', state,
                        f'Motor enable ON but feedback OFF for {dur} cycles.',
                    ))
        else:
            self.motor_mismatch_since = None
            self.detected_faults.discard('motor_fault')
        return events

    def _check_safety_fault(self, state):
        events = []
        if not state['inputs']['I0.1'] and 'safety_fault' not in self.detected_faults:
            self.detected_faults.add('safety_fault')
            events.append(self._event(
                'Safety Fault', 'emergency', 'DIAG_SAFETY', state,
                'Safety sensor (I0.1) indicates unsafe condition – system must stop.',
            ))
        elif state['inputs']['I0.1']:
            self.detected_faults.discard('safety_fault')
        return events

    def _check_communication_loss(self, state):
        events = []
        all_false = all(not v for v in state['inputs'].values())
        if all_false and state['system_running'] and 'comm_loss' not in self.detected_faults:
            self.detected_faults.add('comm_loss')
            events.append(self._event(
                'Communication Loss', 'emergency', 'DIAG_COMM', state,
                'All PLC inputs read FALSE simultaneously – possible I/O module communication loss.',
            ))
        elif not all_false:
            self.detected_faults.discard('comm_loss')
        return events

    def _check_timing_anomaly(self, state):
        events = []
        preset = state['timers']['T1']['preset_ms']
        if preset > 2000 and 'timing_anomaly' not in self.detected_faults:
            self.detected_faults.add('timing_anomaly')
            events.append(self._event(
                'Timing Anomaly', 'warning', 'DIAG_TIMING', state,
                f'Reject timer preset changed to {preset} ms (expected 2000 ms).',
            ))
        elif preset == 2000:
            self.detected_faults.discard('timing_anomaly')
        return events

    def _check_impossible_states(self, state):
        events = []
        if state['inputs']['I0.2'] and not state['outputs']['Q0.0']:
            if 'impossible_state' not in self.detected_faults:
                self.detected_faults.add('impossible_state')
                events.append(self._event(
                    'Impossible State', 'critical', 'DIAG_STATE', state,
                    'Motor feedback ON while motor enable OFF – wiring / sensor fault.',
                ))
        else:
            self.detected_faults.discard('impossible_state')
        return events

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _event(self, fault_type, severity, rule_code, state, description):
        return {
            'fault_type': fault_type,
            'severity': severity,
            'rule_code': rule_code,
            'cycle_number': state['cycle_number'],
            'description': description,
            'system_state': {
                k: state.get(k)
                for k in ('inputs', 'outputs', 'markers', 'system_running', 'system_fault')
            },
            'plc_variables': {**state['inputs'], **state['outputs']},
        }

    def _save_fault_event(self, data):
        try:
            from diagnostics.models import FaultEvent, DiagnosticRule, Alarm

            rule = DiagnosticRule.objects.filter(rule_code=data.get('rule_code')).first()
            fe = FaultEvent.objects.create(
                session_id=self.session_id,
                rule=rule,
                fault_type=data['fault_type'],
                severity=data['severity'],
                cycle_number=data['cycle_number'],
                description=data['description'],
                system_state=data.get('system_state', {}),
                plc_variables=data.get('plc_variables', {}),
            )
            atype = 'fault' if data['severity'] in ('critical', 'emergency') else 'warning'
            Alarm.objects.create(
                event=fe,
                alarm_type=atype,
                message=f"[{data['severity'].upper()}] {data['fault_type']}: "
                        f"{data['description'][:200]}",
            )
            from simulator.models import SimulationSession
            SimulationSession.objects.filter(id=self.session_id).update(
                faults_detected=F('faults_detected') + 1,
            )
        except Exception:
            logger.exception("Failed to persist fault event")

    def reset(self):
        self.detected_faults.clear()
        self.state_buffer.clear()
        self.product_sensor_on_since = None
        self.product_sensor_off_since = None
        self.motor_mismatch_since = None
        self.reject_expected_since = None
