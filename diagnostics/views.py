"""API views for the Diagnostics app."""

import csv
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import DiagnosticRule, FaultEvent, Alarm
from .serializers import DiagnosticRuleSerializer, FaultEventSerializer, AlarmSerializer


# ──────────────────────────────────────────────────────────────────────────────
# Diagnostic rules
# ──────────────────────────────────────────────────────────────────────────────
class DiagnosticRuleViewSet(viewsets.ModelViewSet):
    queryset = DiagnosticRule.objects.all()
    serializer_class = DiagnosticRuleSerializer


@api_view(['POST'])
def toggle_rule(request, rule_id):
    try:
        rule = DiagnosticRule.objects.get(id=rule_id)
    except DiagnosticRule.DoesNotExist:
        return Response({'error': 'Rule not found'}, status=404)
    rule.is_enabled = not rule.is_enabled
    rule.save()
    return Response({'id': rule.id, 'is_enabled': rule.is_enabled})


# ──────────────────────────────────────────────────────────────────────────────
# Fault events
# ──────────────────────────────────────────────────────────────────────────────
class FaultEventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = FaultEventSerializer

    def get_queryset(self):
        qs = FaultEvent.objects.all()
        session_id = self.request.query_params.get('session_id')
        severity = self.request.query_params.get('severity')
        fault_type = self.request.query_params.get('fault_type')
        if session_id:
            qs = qs.filter(session_id=session_id)
        if severity:
            qs = qs.filter(severity=severity)
        if fault_type:
            qs = qs.filter(fault_type__icontains=fault_type)
        return qs


@api_view(['POST'])
def resolve_fault_event(request, event_id):
    try:
        fe = FaultEvent.objects.get(id=event_id)
    except FaultEvent.DoesNotExist:
        return Response({'error': 'Event not found'}, status=404)
    fe.resolved = True
    fe.resolved_at = timezone.now()
    fe.save()
    Alarm.objects.filter(event=fe).update(is_active=False)
    return Response({'status': 'resolved'})


# ──────────────────────────────────────────────────────────────────────────────
# Alarms
# ──────────────────────────────────────────────────────────────────────────────
class AlarmViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AlarmSerializer

    def get_queryset(self):
        qs = Alarm.objects.all()
        active = self.request.query_params.get('active')
        if active == 'true':
            qs = qs.filter(is_active=True, acknowledged=False)
        return qs


@api_view(['POST'])
def acknowledge_alarm(request, alarm_id):
    try:
        alarm = Alarm.objects.get(id=alarm_id)
    except Alarm.DoesNotExist:
        return Response({'error': 'Alarm not found'}, status=404)
    alarm.acknowledged = True
    alarm.acknowledged_at = timezone.now()
    alarm.acknowledged_by = request.data.get('acknowledged_by', 'operator')
    alarm.save()
    return Response({'status': 'acknowledged'})


@api_view(['POST'])
def acknowledge_all_alarms(request):
    Alarm.objects.filter(is_active=True, acknowledged=False).update(
        acknowledged=True,
        acknowledged_at=timezone.now(),
        acknowledged_by=request.data.get('acknowledged_by', 'operator'),
    )
    return Response({'status': 'all_acknowledged'})


# ──────────────────────────────────────────────────────────────────────────────
# Export
# ──────────────────────────────────────────────────────────────────────────────
@api_view(['GET'])
def export_faults_csv(request):
    session_id = request.query_params.get('session_id')
    qs = FaultEvent.objects.order_by('timestamp')
    if session_id:
        qs = qs.filter(session_id=session_id)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="fault_events.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'id', 'session_id', 'fault_type', 'severity', 'timestamp',
        'cycle_number', 'description', 'resolved',
    ])
    for ev in qs:
        writer.writerow([
            ev.id, ev.session_id, ev.fault_type, ev.severity,
            ev.timestamp.isoformat(), ev.cycle_number,
            ev.description, ev.resolved,
        ])
    return response


# ──────────────────────────────────────────────────────────────────────────────
# Stats
# ──────────────────────────────────────────────────────────────────────────────
@api_view(['GET'])
def fault_stats(request):
    """Aggregated fault statistics."""
    from django.db.models import Count
    by_type = list(
        FaultEvent.objects.values('fault_type')
        .annotate(count=Count('id'))
        .order_by('-count')
    )
    by_severity = list(
        FaultEvent.objects.values('severity')
        .annotate(count=Count('id'))
        .order_by('-count')
    )
    return Response({
        'by_type': by_type,
        'by_severity': by_severity,
        'total': FaultEvent.objects.count(),
    })
