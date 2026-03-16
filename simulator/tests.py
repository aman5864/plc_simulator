"""Tests for the Simulator app."""

from django.test import TestCase
from simulator.models import SimulationSession, FaultScenario
from simulator.engine import PLCMemory, ProcessSimulator, PLCLogicExecutor, FaultInjector


class PLCMemoryTest(TestCase):
    def test_reset(self):
        mem = PLCMemory()
        mem.inputs['I0.0'] = True
        mem.reset()
        self.assertFalse(mem.inputs['I0.0'])

    def test_timer_lifecycle(self):
        mem = PLCMemory()
        mem.start_timer('T1')
        self.assertTrue(mem.timers['T1']['running'])
        self.assertFalse(mem.timers['T1']['done'])

        # Advance timer
        for _ in range(4):
            mem.update_timer('T1', 500)
        self.assertTrue(mem.timers['T1']['done'])

        mem.reset_timer('T1')
        self.assertFalse(mem.timers['T1']['running'])
        self.assertEqual(mem.timers['T1']['elapsed_ms'], 0)


class ProcessSimulatorTest(TestCase):
    def test_initial_state(self):
        proc = ProcessSimulator()
        self.assertEqual(proc.total_products, 0)
        self.assertFalse(proc.conveyor_running)

    def test_products_generated_when_running(self):
        proc = ProcessSimulator()
        proc.product_interval = 5
        for _ in range(10):
            proc.update(motor_running=True, reject_actuator=False,
                        speed_setpoint=75, cycle_ms=500)
        self.assertGreater(proc.total_products, 0)


class PLCLogicExecutorTest(TestCase):
    def test_start_enables_motor(self):
        mem = PLCMemory()
        logic = PLCLogicExecutor()
        mem.inputs['I0.3'] = True   # Start command
        mem.inputs['I0.1'] = True   # Safety OK
        logic.execute(mem, {'defective_detected': False}, 500)
        self.assertTrue(mem.outputs['Q0.0'])  # Motor enabled

    def test_safety_stops_motor(self):
        mem = PLCMemory()
        logic = PLCLogicExecutor()
        mem.inputs['I0.3'] = True
        mem.inputs['I0.1'] = True
        logic.execute(mem, {'defective_detected': False}, 500)
        self.assertTrue(mem.outputs['Q0.0'])
        # Remove safety
        mem.inputs['I0.1'] = False
        logic.execute(mem, {'defective_detected': False}, 500)
        self.assertFalse(mem.outputs['Q0.0'])


class FaultInjectorTest(TestCase):
    def test_sensor_stuck_on(self):
        mem = PLCMemory()
        proc = ProcessSimulator()
        mem.inputs['I0.0'] = False
        FaultInjector.apply_faults(mem, proc, [
            {'fault_type': 'sensor_stuck_on', 'parameters': {'target': 'I0.0'}},
        ])
        self.assertTrue(mem.inputs['I0.0'])

    def test_actuator_failure(self):
        mem = PLCMemory()
        proc = ProcessSimulator()
        mem.outputs['Q0.1'] = True
        FaultInjector.apply_faults(mem, proc, [
            {'fault_type': 'actuator_failure', 'parameters': {'target': 'Q0.1'}},
        ])
        self.assertFalse(mem.outputs['Q0.1'])


class SimulationSessionModelTest(TestCase):
    def test_create_session(self):
        s = SimulationSession.objects.create(name='Test Session')
        self.assertEqual(s.status, 'idle')
        self.assertEqual(str(s), 'Test Session (Idle)')
