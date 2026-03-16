"""
PLC Simulation Engine
Simulates a Siemens-style PLC controlling a conveyor inspection line.
Runs the PLC scan cycle (read inputs → execute logic → write outputs) in a background thread.
"""

import threading
import time
import random
import logging
from collections import deque
from django.utils import timezone

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global engine registry – one engine per session
# ---------------------------------------------------------------------------
_engines = {}
_engines_lock = threading.Lock()


def get_engine(session_id):
    with _engines_lock:
        return _engines.get(session_id)


def create_engine(session_id):
    with _engines_lock:
        if session_id in _engines:
            _engines[session_id].stop()
        engine = SimulationEngine(session_id)
        _engines[session_id] = engine
        return engine


def remove_engine(session_id):
    with _engines_lock:
        if session_id in _engines:
            _engines[session_id].stop()
            del _engines[session_id]


# ---------------------------------------------------------------------------
# Product – items travelling on the conveyor
# ---------------------------------------------------------------------------
class Product:
    _next_id = 1

    def __init__(self, defective=False):
        self.id = Product._next_id
        Product._next_id += 1
        self.position = 0.0  # mm along conveyor
        self.defective = defective
        self.detected = False
        self.rejected = False


# ---------------------------------------------------------------------------
# PLC Memory – mirrors Siemens I/Q/M/T/C address space
# ---------------------------------------------------------------------------
class PLCMemory:

    def __init__(self):
        self.reset()

    def reset(self):
        # Inputs (I) — sensor signals read by PLC
        self.inputs = {
            'I0.0': False,   # Product sensor
            'I0.1': True,    # Safety sensor (NC contact – TRUE = safe)
            'I0.2': False,   # Motor running feedback
            'I0.3': False,   # Start command
            'I0.4': False,   # Stop command
        }
        # Outputs (Q) — actuator commands from PLC
        self.outputs = {
            'Q0.0': False,   # Motor enable
            'Q0.1': False,   # Reject actuator
            'Q0.2': False,   # Warning light
            'Q0.3': False,   # Fault light
        }
        # Markers (M) — internal PLC flags
        self.markers = {
            'M0.0': False,   # Product detected (latched)
            'M0.1': False,   # Reject command
            'M0.2': False,   # System fault
            'M0.3': False,   # System running
            'M0.4': True,    # First scan
            'M0.5': False,   # Defective product flag
        }
        # Timers
        self.timers = {
            'T1': {'running': False, 'elapsed_ms': 0, 'preset_ms': 2000, 'done': False},
            'T2': {'running': False, 'elapsed_ms': 0, 'preset_ms': 500, 'done': False},
            'T3': {'running': False, 'elapsed_ms': 0, 'preset_ms': 10000, 'done': False},
            'T4': {'running': False, 'elapsed_ms': 0, 'preset_ms': 3000, 'done': False},
        }
        # Counters
        self.counters = {'C1': 0, 'C2': 0, 'C3': 0}
        # Analog / word values
        self.analogs = {'MW10': 0, 'MW12': 75}

    # Timer helpers
    def update_timer(self, name, cycle_ms):
        t = self.timers[name]
        if t['running']:
            t['elapsed_ms'] += cycle_ms
            if t['elapsed_ms'] >= t['preset_ms']:
                t['done'] = True

    def start_timer(self, name):
        t = self.timers[name]
        if not t['running']:
            t['running'] = True
            t['elapsed_ms'] = 0
            t['done'] = False

    def reset_timer(self, name):
        t = self.timers[name]
        t['running'] = False
        t['elapsed_ms'] = 0
        t['done'] = False

    def get_state_dict(self):
        return {
            'inputs': dict(self.inputs),
            'outputs': dict(self.outputs),
            'markers': dict(self.markers),
            'timers': {k: dict(v) for k, v in self.timers.items()},
            'counters': dict(self.counters),
            'analogs': dict(self.analogs),
        }


# ---------------------------------------------------------------------------
# Process Simulator – physics of the conveyor line
# ---------------------------------------------------------------------------
class ProcessSimulator:
    CONVEYOR_LENGTH = 1000.0   # mm
    SENSOR_POSITION = 400.0    # mm
    REJECT_POSITION = 600.0    # mm
    SENSOR_RANGE = 40.0        # mm
    REJECT_RANGE = 60.0        # mm

    def __init__(self):
        self.products: list[Product] = []
        self.conveyor_running = False
        self.conveyor_speed = 0.0
        self.product_interval = 30  # cycles between new products
        self.cycles_since_product = 0
        self.defect_rate = 0.3
        self.total_products = 0
        self.total_rejected = 0
        self.total_passed = 0
        self.rng = random.Random(42)

    def reset(self):
        self.products.clear()
        self.conveyor_running = False
        self.conveyor_speed = 0.0
        self.cycles_since_product = 0
        self.total_products = 0
        self.total_rejected = 0
        self.total_passed = 0
        self.rng = random.Random(42)

    def update(self, motor_running, reject_actuator, speed_setpoint, cycle_ms):
        self.conveyor_running = motor_running
        self.conveyor_speed = speed_setpoint * 0.5 if motor_running else 0.0
        self.reject_active = reject_actuator

        # Generate products
        if self.conveyor_running:
            self.cycles_since_product += 1
            if self.cycles_since_product >= self.product_interval:
                self.cycles_since_product = 0
                p = Product(defective=self.rng.random() < self.defect_rate)
                self.products.append(p)
                self.total_products += 1

        # Move products & check interactions
        to_remove = []
        for p in self.products:
            if self.conveyor_running:
                p.position += self.conveyor_speed

            # Reject actuator catches product
            if (reject_actuator and not p.rejected
                    and abs(p.position - self.REJECT_POSITION) < self.REJECT_RANGE):
                p.rejected = True
                self.total_rejected += 1
                to_remove.append(p)

            # Product exits conveyor
            if p.position >= self.CONVEYOR_LENGTH:
                if not p.rejected:
                    self.total_passed += 1
                to_remove.append(p)

        for p in to_remove:
            if p in self.products:
                self.products.remove(p)

        return self._sensor_readings()

    def _sensor_readings(self):
        product_at_sensor = any(
            abs(p.position - self.SENSOR_POSITION) < self.SENSOR_RANGE
            for p in self.products
        )
        defective_at_sensor = any(
            abs(p.position - self.SENSOR_POSITION) < self.SENSOR_RANGE and p.defective
            for p in self.products
        )
        return {
            'product_sensor': product_at_sensor,
            'defective_detected': defective_at_sensor,
            'safety_ok': True,
            'motor_feedback': self.conveyor_running,
        }

    def get_product_positions(self):
        return [
            {
                'id': p.id,
                'position': round(p.position, 1),
                'defective': p.defective,
                'detected': p.detected,
                'rejected': p.rejected,
            }
            for p in self.products
        ]


# ---------------------------------------------------------------------------
# PLC Logic Executor – ladder-logic equivalent
# ---------------------------------------------------------------------------
class PLCLogicExecutor:

    def execute(self, mem: PLCMemory, sensor_readings: dict, cycle_ms: int):
        # --- Network 1: Start / Stop ---
        if mem.inputs['I0.3']:
            mem.markers['M0.3'] = True
            mem.analogs['MW10'] = mem.analogs['MW12']
        if mem.inputs['I0.4']:
            mem.markers['M0.3'] = False
        if not mem.inputs['I0.1']:  # safety
            mem.markers['M0.3'] = False
            mem.markers['M0.2'] = True

        # --- Network 2: Motor control ---
        mem.outputs['Q0.0'] = mem.markers['M0.3'] and mem.inputs['I0.1']

        # --- Network 3: Product detection ---
        if mem.inputs['I0.0'] and mem.outputs['Q0.0']:
            if not mem.markers['M0.0']:
                mem.markers['M0.0'] = True
                mem.counters['C1'] += 1
            if sensor_readings.get('defective_detected'):
                mem.markers['M0.5'] = True

        # --- Network 4: Reject sequence ---
        if mem.markers['M0.0'] and mem.markers['M0.5']:
            mem.markers['M0.1'] = True
            mem.start_timer('T1')

        mem.update_timer('T1', cycle_ms)

        if mem.timers['T1']['done'] and mem.markers['M0.1']:
            mem.outputs['Q0.1'] = True
            mem.start_timer('T2')

        mem.update_timer('T2', cycle_ms)

        if mem.timers['T2']['done']:
            mem.outputs['Q0.1'] = False
            mem.markers['M0.0'] = False
            mem.markers['M0.1'] = False
            mem.markers['M0.5'] = False
            mem.reset_timer('T1')
            mem.reset_timer('T2')
            mem.counters['C2'] += 1

        # Reset detection when product leaves sensor and no reject pending
        if not mem.inputs['I0.0'] and not mem.markers['M0.1']:
            mem.markers['M0.0'] = False
            mem.markers['M0.5'] = False

        # --- Network 5: Sensor-stuck watchdog ---
        if mem.inputs['I0.0']:
            mem.update_timer('T3', cycle_ms)
        else:
            mem.reset_timer('T3')
        if mem.timers['T3']['done']:
            mem.markers['M0.2'] = True
            mem.outputs['Q0.2'] = True

        # --- Network 6: Motor feedback watchdog ---
        if mem.outputs['Q0.0'] and not mem.inputs['I0.2']:
            mem.update_timer('T4', cycle_ms)
        else:
            mem.reset_timer('T4')
        if mem.timers['T4']['done']:
            mem.markers['M0.2'] = True
            mem.outputs['Q0.3'] = True

        # --- Network 7: Fault / warning lights ---
        mem.outputs['Q0.3'] = mem.markers['M0.2']

        mem.markers['M0.4'] = False  # clear first-scan flag


# ---------------------------------------------------------------------------
# Fault Injector – modifies PLC memory to simulate faults
# ---------------------------------------------------------------------------
class FaultInjector:

    @staticmethod
    def apply_faults(memory: PLCMemory, process: ProcessSimulator, active_faults: list):
        for f in active_faults:
            ft = f.get('fault_type', '')
            params = f.get('parameters', {})

            if ft == 'sensor_stuck_on':
                memory.inputs[params.get('target', 'I0.0')] = True

            elif ft == 'sensor_stuck_off':
                memory.inputs[params.get('target', 'I0.0')] = False

            elif ft == 'sensor_intermittent':
                if random.random() < params.get('frequency', 0.3):
                    tgt = params.get('target', 'I0.0')
                    memory.inputs[tgt] = not memory.inputs[tgt]

            elif ft == 'timing_delay':
                delay = params.get('delay_ms', 1000)
                memory.timers['T1']['preset_ms'] = 2000 + delay

            elif ft == 'actuator_failure':
                memory.outputs[params.get('target', 'Q0.1')] = False

            elif ft == 'communication_loss':
                for key in memory.inputs:
                    memory.inputs[key] = False
                memory.inputs['I0.1'] = False

            elif ft == 'logic_error':
                memory.markers['M0.1'] = not memory.markers['M0.1']

            elif ft == 'safety_failure':
                memory.inputs['I0.1'] = False

            elif ft == 'motor_fault':
                memory.inputs['I0.2'] = False
                memory.outputs['Q0.0'] = False

            elif ft == 'speed_deviation':
                dev = params.get('deviation_percent', 50)
                process.conveyor_speed *= (1 + dev / 100.0)


# ---------------------------------------------------------------------------
# Simulation Engine – orchestrates one session
# ---------------------------------------------------------------------------
class SimulationEngine:

    def __init__(self, session_id):
        self.session_id = session_id
        self.memory = PLCMemory()
        self.process = ProcessSimulator()
        self.logic = PLCLogicExecutor()
        self.fault_injector = FaultInjector()

        self.running = False
        self.paused = False
        self.cycle_count = 0
        self.scan_cycle_ms = 500

        self._thread = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

        self.active_faults: list[dict] = []
        self.state_history = deque(maxlen=1000)
        self.current_state: dict = {}
        self._diagnostic_callbacks = []
        self.start_time = None

    # Configuration
    def configure(self, scan_cycle_ms=500, defect_rate=0.3, product_interval=30):
        self.scan_cycle_ms = scan_cycle_ms
        self.process.defect_rate = defect_rate
        self.process.product_interval = product_interval

    # Lifecycle
    def start(self):
        if self.running:
            return
        self.running = True
        self.paused = False
        self._stop_event.clear()
        self.start_time = timezone.now()
        self.memory.inputs['I0.3'] = True
        self.memory.inputs['I0.4'] = False
        self._update_session_status('running')
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("Engine started for session %s", self.session_id)

    def stop(self):
        if not self.running:
            return
        self.running = False
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)
        self._update_session_status('stopped')
        logger.info("Engine stopped for session %s", self.session_id)

    def pause(self):
        self.paused = True
        self._update_session_status('paused')

    def resume(self):
        self.paused = False
        self._update_session_status('running')

    def reset(self):
        if self.running:
            self.stop()
        self.memory.reset()
        self.process.reset()
        self.cycle_count = 0
        self.active_faults.clear()
        self.state_history.clear()
        self.current_state = {}
        self._update_session_status('idle')

    # Fault injection
    def inject_fault(self, fault_type, parameters=None):
        fault = {
            'fault_type': fault_type,
            'parameters': parameters or {},
            'injected_at_cycle': self.cycle_count,
            'injected_at': timezone.now().isoformat(),
        }
        with self._lock:
            self.active_faults.append(fault)
        logger.info("Fault injected: %s params=%s", fault_type, parameters)
        return fault

    def clear_fault(self, fault_type):
        with self._lock:
            self.active_faults = [
                f for f in self.active_faults if f['fault_type'] != fault_type
            ]
        self.memory.timers['T1']['preset_ms'] = 2000
        logger.info("Fault cleared: %s", fault_type)

    def clear_all_faults(self):
        with self._lock:
            self.active_faults.clear()
        self.memory.timers['T1']['preset_ms'] = 2000
        self.memory.markers['M0.2'] = False
        self.memory.outputs['Q0.2'] = False
        self.memory.outputs['Q0.3'] = False
        logger.info("All faults cleared")

    # State access
    def get_state(self):
        with self._lock:
            return dict(self.current_state)

    def register_diagnostic_callback(self, callback):
        self._diagnostic_callbacks.append(callback)

    # ---- internal -----------------------------------------------------------
    def _run_loop(self):
        while self.running and not self._stop_event.is_set():
            if not self.paused:
                try:
                    self._scan_cycle()
                except Exception:
                    logger.exception("Scan-cycle error in session %s", self.session_id)
                    self._update_session_status('error')
                    break
            self._stop_event.wait(timeout=self.scan_cycle_ms / 1000.0)

    def _scan_cycle(self):
        self.cycle_count += 1

        # 1. Process physics → raw sensor readings
        sensor_readings = self.process.update(
            motor_running=self.memory.outputs['Q0.0'],
            reject_actuator=self.memory.outputs['Q0.1'],
            speed_setpoint=self.memory.analogs['MW10'],
            cycle_ms=self.scan_cycle_ms,
        )

        # 2. Map sensor readings to PLC inputs
        self.memory.inputs['I0.0'] = sensor_readings['product_sensor']
        self.memory.inputs['I0.1'] = sensor_readings['safety_ok']
        self.memory.inputs['I0.2'] = sensor_readings['motor_feedback']

        # 3. Apply fault injection (after sensors, before logic)
        with self._lock:
            if self.active_faults:
                self.fault_injector.apply_faults(
                    self.memory, self.process, self.active_faults
                )

        # 4. Execute PLC logic
        self.logic.execute(self.memory, sensor_readings, self.scan_cycle_ms)

        # 5. Build state snapshot
        state = self._build_state()
        with self._lock:
            self.current_state = state
            self.state_history.append(state)

        # 6. Diagnostics
        for cb in self._diagnostic_callbacks:
            try:
                cb(state, list(self.state_history))
            except Exception:
                logger.exception("Diagnostic callback error")

        # 7. Periodic DB logging (every 10 cycles)
        if self.cycle_count % 10 == 0:
            self._log_state_to_db(state)

        # 8. Periodic stats update (every 20 cycles)
        if self.cycle_count % 20 == 0:
            self._update_session_stats()

    def _build_state(self):
        return {
            'cycle_number': self.cycle_count,
            'timestamp': timezone.now().isoformat(),
            'inputs': dict(self.memory.inputs),
            'outputs': dict(self.memory.outputs),
            'markers': dict(self.memory.markers),
            'timers': {k: dict(v) for k, v in self.memory.timers.items()},
            'counters': dict(self.memory.counters),
            'analogs': dict(self.memory.analogs),
            'process': {
                'conveyor_running': self.process.conveyor_running,
                'conveyor_speed': round(self.process.conveyor_speed, 2),
                'products': self.process.get_product_positions(),
                'total_products': self.process.total_products,
                'total_rejected': self.process.total_rejected,
                'total_passed': self.process.total_passed,
            },
            'active_faults': [f['fault_type'] for f in self.active_faults],
            'system_running': self.memory.markers['M0.3'],
            'system_fault': self.memory.markers['M0.2'],
        }

    # DB helpers (lazy imports to avoid circular deps)
    def _log_state_to_db(self, state):
        try:
            from simulator.models import SystemStateLog
            SystemStateLog.objects.create(
                session_id=self.session_id,
                cycle_number=state['cycle_number'],
                product_sensor=state['inputs']['I0.0'],
                safety_sensor=state['inputs']['I0.1'],
                motor_feedback=state['inputs']['I0.2'],
                motor_enable=state['outputs']['Q0.0'],
                reject_actuator=state['outputs']['Q0.1'],
                warning_light=state['outputs']['Q0.2'],
                fault_light=state['outputs']['Q0.3'],
                conveyor_speed=state['process']['conveyor_speed'],
                product_count=state['counters']['C1'],
                reject_count=state['counters']['C2'],
                product_detected=state['markers']['M0.0'],
                reject_in_progress=state['markers']['M0.1'],
                system_fault=state['markers']['M0.2'],
                system_running=state['markers']['M0.3'],
            )
        except Exception:
            logger.exception("Failed to log state to DB")

    def _update_session_status(self, status):
        try:
            from simulator.models import SimulationSession
            session = SimulationSession.objects.get(id=self.session_id)
            session.status = status
            if status == 'running' and not session.started_at:
                session.started_at = timezone.now()
            elif status in ('stopped', 'error'):
                session.stopped_at = timezone.now()
            session.save()
        except Exception:
            logger.exception("Failed to update session status")

    def _update_session_stats(self):
        try:
            from simulator.models import SimulationSession
            SimulationSession.objects.filter(id=self.session_id).update(
                total_cycles=self.cycle_count,
                products_processed=self.process.total_products,
                products_rejected=self.process.total_rejected,
            )
        except Exception:
            logger.exception("Failed to update session stats")
