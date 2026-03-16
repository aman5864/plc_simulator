"""Dashboard views – serve HTML pages."""

from django.shortcuts import render, get_object_or_404
from simulator.models import SimulationSession, FaultScenario
from diagnostics.models import FaultEvent, Alarm, DiagnosticRule


def index(request):
    """Main dashboard page."""
    sessions = SimulationSession.objects.all()[:10]
    recent_faults = FaultEvent.objects.order_by('-timestamp')[:10]
    active_alarms = Alarm.objects.filter(is_active=True, acknowledged=False)[:10]
    return render(request, 'dashboard/index.html', {
        'sessions': sessions,
        'recent_faults': recent_faults,
        'active_alarms': active_alarms,
    })


def simulation_view(request):
    """Simulation control page."""
    sessions = SimulationSession.objects.all()
    scenarios = FaultScenario.objects.all()
    return render(request, 'dashboard/simulation.html', {
        'sessions': sessions,
        'scenarios': scenarios,
    })


def faults_view(request):
    """Fault scenario management page."""
    scenarios = FaultScenario.objects.all()
    return render(request, 'dashboard/faults.html', {
        'scenarios': scenarios,
    })


def logs_view(request):
    """Fault event logs page."""
    session_id = request.GET.get('session_id')
    severity = request.GET.get('severity')
    qs = FaultEvent.objects.all()
    if session_id:
        qs = qs.filter(session_id=session_id)
    if severity:
        qs = qs.filter(severity=severity)
    events = qs[:200]
    sessions = SimulationSession.objects.all()
    return render(request, 'dashboard/logs.html', {
        'events': events,
        'sessions': sessions,
        'current_session': session_id,
        'current_severity': severity,
    })


def diagnostics_view(request):
    """Diagnostic rules and alarms page."""
    rules = DiagnosticRule.objects.all()
    alarms = Alarm.objects.order_by('-created_at')[:50]
    return render(request, 'dashboard/diagnostics.html', {
        'rules': rules,
        'alarms': alarms,
    })


def session_detail(request, session_id):
    """Detailed view for a single session."""
    session = get_object_or_404(SimulationSession, id=session_id)
    faults = FaultEvent.objects.filter(session=session).order_by('-timestamp')[:50]
    scenarios = FaultScenario.objects.all()
    return render(request, 'dashboard/session_detail.html', {
        'session': session,
        'faults': faults,
        'scenarios': scenarios,
    })
