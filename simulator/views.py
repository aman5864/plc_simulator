"""API views for the Simulator app."""

import csv
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import SimulationSession, FaultScenario, ActiveFault, SystemStateLog
from .serializers import (
    SimulationSessionSerializer,
    SimulationSessionCreateSerializer,
    FaultScenarioSerializer,
    ActiveFaultSerializer,
    SystemStateLogSerializer,
)
from .engine import get_engine, create_engine, remove_engine
from diagnostics.detector import DiagnosticDetector


# ──────────────────────────────────────────────────────────────────────────────
# Session CRUD
# ──────────────────────────────────────────────────────────────────────────────
class SimulationSessionViewSet(viewsets.ModelViewSet):
    queryset = SimulationSession.objects.all()
    serializer_class = SimulationSessionSerializer

    def get_serializer_class(self):
        if self.action == 'create':
            return SimulationSessionCreateSerializer
        return SimulationSessionSerializer


class FaultScenarioViewSet(viewsets.ModelViewSet):
    queryset = FaultScenario.objects.all()
    serializer_class = FaultScenarioSerializer


# ──────────────────────────────────────────────────────────────────────────────
# Simulation control
# ──────────────────────────────────────────────────────────────────────────────
@api_view(['POST'])
def start_simulation(request, session_id):
    """Start (or restart) the simulation engine for a session."""
    try:
        session = SimulationSession.objects.get(id=session_id)
    except SimulationSession.DoesNotExist:
        return Response({'error': 'Session not found'}, status=404)

    engine = create_engine(session_id)
    engine.configure(
        scan_cycle_ms=session.scan_cycle_ms,
        defect_rate=float(request.data.get('defect_rate', 0.3)),
        product_interval=int(request.data.get('product_interval', 30)),
    )

    # Attach diagnostics
    detector = DiagnosticDetector(session_id)
    engine.register_diagnostic_callback(detector.check)

    engine.start()
    return Response({'status': 'started', 'session_id': session_id})


@api_view(['POST'])
def stop_simulation(request, session_id):
    engine = get_engine(session_id)
    if engine:
        engine.stop()
        return Response({'status': 'stopped'})
    return Response({'error': 'No running engine'}, status=404)


@api_view(['POST'])
def pause_simulation(request, session_id):
    engine = get_engine(session_id)
    if engine:
        engine.pause()
        return Response({'status': 'paused'})
    return Response({'error': 'No running engine'}, status=404)


@api_view(['POST'])
def resume_simulation(request, session_id):
    engine = get_engine(session_id)
    if engine:
        engine.resume()
        return Response({'status': 'running'})
    return Response({'error': 'No running engine'}, status=404)


@api_view(['POST'])
def reset_simulation(request, session_id):
    engine = get_engine(session_id)
    if engine:
        engine.reset()
    # Also reset DB counters
    SimulationSession.objects.filter(id=session_id).update(
        total_cycles=0,
        products_processed=0,
        products_rejected=0,
        faults_detected=0,
        status='idle',
        started_at=None,
        stopped_at=None,
    )
    return Response({'status': 'reset'})


# ──────────────────────────────────────────────────────────────────────────────
# Fault injection
# ──────────────────────────────────────────────────────────────────────────────
@api_view(['POST'])
def inject_fault(request, session_id):
    engine = get_engine(session_id)
    if not engine:
        return Response({'error': 'No running engine'}, status=404)

    fault_type = request.data.get('fault_type')
    parameters = request.data.get('parameters', {})
    scenario_id = request.data.get('scenario_id')

    if not fault_type:
        return Response({'error': 'fault_type is required'}, status=400)

    fault = engine.inject_fault(fault_type, parameters)

    # Persist in DB
    if scenario_id:
        try:
            scenario = FaultScenario.objects.get(id=scenario_id)
            ActiveFault.objects.create(
                session_id=session_id,
                scenario=scenario,
                injected_at_cycle=engine.cycle_count,
            )
        except FaultScenario.DoesNotExist:
            pass

    return Response({'status': 'injected', 'fault': fault})


@api_view(['POST'])
def clear_fault(request, session_id):
    engine = get_engine(session_id)
    if not engine:
        return Response({'error': 'No running engine'}, status=404)

    fault_type = request.data.get('fault_type')
    if fault_type:
        engine.clear_fault(fault_type)
        ActiveFault.objects.filter(
            session_id=session_id,
            scenario__fault_type=fault_type,
            is_active=True,
        ).update(is_active=False, resolved_at=timezone.now())
    else:
        engine.clear_all_faults()
        ActiveFault.objects.filter(
            session_id=session_id,
            is_active=True,
        ).update(is_active=False, resolved_at=timezone.now())

    return Response({'status': 'cleared'})


# ──────────────────────────────────────────────────────────────────────────────
# Real-time state (polled by the dashboard JS)
# ──────────────────────────────────────────────────────────────────────────────
@api_view(['GET'])
def simulation_state(request, session_id):
    engine = get_engine(session_id)
    if engine:
        return Response(engine.get_state())

    # Fallback: return latest DB snapshot
    log = SystemStateLog.objects.filter(session_id=session_id).first()
    if log:
        return Response(SystemStateLogSerializer(log).data)

    return Response({'status': 'no_data'})


@api_view(['GET'])
def active_faults_list(request, session_id):
    qs = ActiveFault.objects.filter(session_id=session_id, is_active=True)
    return Response(ActiveFaultSerializer(qs, many=True).data)


# ──────────────────────────────────────────────────────────────────────────────
# State-log history + CSV export
# ──────────────────────────────────────────────────────────────────────────────
@api_view(['GET'])
def state_history(request, session_id):
    limit = int(request.query_params.get('limit', 100))
    qs = SystemStateLog.objects.filter(session_id=session_id).order_by('-cycle_number')[:limit]
    return Response(SystemStateLogSerializer(qs, many=True).data)


@api_view(['GET'])
def export_state_csv(request, session_id):
    qs = SystemStateLog.objects.filter(session_id=session_id).order_by('cycle_number')
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="session_{session_id}_state.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'cycle', 'timestamp', 'product_sensor', 'safety_sensor', 'motor_feedback',
        'motor_enable', 'reject_actuator', 'warning_light', 'fault_light',
        'conveyor_speed', 'product_count', 'reject_count',
        'product_detected', 'reject_in_progress', 'system_fault', 'system_running',
    ])
    for row in qs:
        writer.writerow([
            row.cycle_number, row.timestamp.isoformat(),
            row.product_sensor, row.safety_sensor, row.motor_feedback,
            row.motor_enable, row.reject_actuator, row.warning_light, row.fault_light,
            row.conveyor_speed, row.product_count, row.reject_count,
            row.product_detected, row.reject_in_progress, row.system_fault, row.system_running,
        ])
    return response


# ──────────────────────────────────────────────────────────────────────────────
# Dashboard summary helpers
# ──────────────────────────────────────────────────────────────────────────────
@api_view(['GET'])
def dashboard_summary(request):
    """Aggregate KPIs across all sessions."""
    from django.db.models import Sum, Count
    from diagnostics.models import FaultEvent, Alarm

    sessions = SimulationSession.objects.all()
    total_sessions = sessions.count()
    running_sessions = sessions.filter(status='running').count()
    total_faults = FaultEvent.objects.count()
    active_alarms = Alarm.objects.filter(is_active=True, acknowledged=False).count()
    total_products = sessions.aggregate(s=Sum('products_processed'))['s'] or 0
    total_rejected = sessions.aggregate(s=Sum('products_rejected'))['s'] or 0

    recent_faults = FaultEvent.objects.order_by('-timestamp')[:10]
    from diagnostics.serializers import FaultEventSerializer
    return Response({
        'total_sessions': total_sessions,
        'running_sessions': running_sessions,
        'total_faults': total_faults,
        'active_alarms': active_alarms,
        'total_products': total_products,
        'total_rejected': total_rejected,
        'recent_faults': FaultEventSerializer(recent_faults, many=True).data,
    })
