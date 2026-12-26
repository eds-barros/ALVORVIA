"""Contagens acadêmicas do painel de início, sem carregar as listas das telas."""

from __future__ import annotations

import uuid
from collections import Counter
from datetime import timedelta

from django.utils import timezone

from apps.academic import grading, results
from apps.academic.models import AttendanceAlert, ClassResult, Lesson
from apps.curriculum.interfaces import class_groups_for, sections_in
from apps.institution.interfaces import running_periods

ALERT_DAYS = 7


def overview(unit_ids: set[uuid.UUID]) -> dict[str, int]:
    """Pendências das unidades nos períodos letivos em andamento."""
    today = timezone.localdate()
    periods = [p for p in running_periods() if p.unit_id in unit_ids]
    sections = sections_in(list(unit_ids), [p.id for p in periods])
    stages = grading.default_stages(sections)
    closed = grading.closed_sections(stages)
    groups = [g for p in periods for g in class_groups_for(p.unit_id, p.id)]
    found = dict(
        ClassResult.objects.filter(class_group_id__in=[g.id for g in groups]).values_list("class_group_id", "status")
    )
    states = Counter(found.values())
    waiting = [g for g in groups if found.get(g.id, ClassResult.Status.OPEN) == ClassResult.Status.OPEN]
    waiting_ids = {g.id for g in waiting}
    pending = results.pending_by_group(waiting, [x for x in sections if x.class_group_id in waiting_ids])
    alerts = AttendanceAlert.objects.filter(unit_id__in=unit_ids, created_at__date__gte=today - timedelta(ALERT_DAYS))
    return {
        "lessons_pending": Lesson.objects.filter(
            section_id__in=[x.id for x in sections], date__lte=today, attendance_taken_at__isnull=True
        ).count(),
        "students_flagged": alerts.values("enrollment_id").distinct().count(),
        "closings_overdue": sum(today > st.entry_deadline and x not in closed for x, st in stages.items()),
        "results_to_compute": sum(not items for items in pending.values()),
        "results_to_publish": states[ClassResult.Status.COMPUTED],
    }
