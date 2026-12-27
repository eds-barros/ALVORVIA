"""Contagens acadêmicas do painel de início, sem carregar as listas das telas."""

from __future__ import annotations

import hashlib
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.db.models import Count, OuterRef, Q, Subquery, Sum
from django.utils import timezone

from apps.academic import grading, results, schemes
from apps.academic.frequency import ZERO, Tally
from apps.academic.models import Attendance, AttendanceAlert, ClassResult, Lesson, StageResult
from apps.curriculum.interfaces import SectionInfo, class_groups_query, sections_in
from apps.enrollment.interfaces import active_members
from apps.institution.interfaces import period_stages, running_periods, stages_by_period

ALERT_DAYS = 7


def overview(unit_ids: set[uuid.UUID]) -> dict[str, int]:
    """Pendências das unidades nos períodos letivos em andamento."""
    today = timezone.localdate()
    periods = [p for p in running_periods() if p.unit_id in unit_ids]
    sections = sections_in(list(unit_ids), [p.id for p in periods])
    # Uma leitura dos diários fechados serve às três contagens: é a consulta mais cara do resumo.
    closed = grading.closed_pairs(st.id for found in stages_by_period([p.id for p in periods]).values() for st in found)
    stages = grading.default_stages(sections, closed)
    groups = dict(
        class_groups_query()
        .filter(academic_period_id__in=[p.id for p in periods])
        .values_list("id", "academic_period_id")
    )
    found = dict(ClassResult.objects.filter(class_group_id__in=list(groups)).values_list("class_group_id", "status"))
    states = Counter(found.values())
    waiting = {g: p for g, p in groups.items() if found.get(g, ClassResult.Status.OPEN) == ClassResult.Status.OPEN}
    pending = results.pending_by_period(waiting, [x for x in sections if x.class_group_id in waiting], closed)
    alerts = AttendanceAlert.objects.filter(unit_id__in=unit_ids, created_at__date__gte=today - timedelta(ALERT_DAYS))
    return {
        "lessons_pending": Lesson.objects.filter(
            section_id__in=[x.id for x in sections], date__lte=today, attendance_taken_at__isnull=True
        ).count(),
        "students_flagged": alerts.values("enrollment_id").distinct().count(),
        "closings_overdue": sum(today > st.entry_deadline and (x, st.id) not in closed for x, st in stages.items()),
        "results_to_compute": sum(not items for items in pending.values()),
        "results_to_publish": states[ClassResult.Status.COMPUTED],
    }


#: Faixas de desempenho, em percentual da nota máxima: a partir de 90, 70 e 50; a última é o que sobra.
BANDS = (90, 70, 50)
CHARTS_SECONDS = 15 * 60


@dataclass(frozen=True, slots=True)
class Performance:
    """Média de cada aluno nas etapas fechadas, em percentual da nota máxima do sistema de avaliação."""

    average_pct: Decimal | None
    bands: list[int]

    @property
    def students(self) -> int:
        return sum(self.bands)


@dataclass(frozen=True, slots=True)
class Charts:
    performance: Performance
    #: Horas-aula com chamada. A falta justificada conta como falta (RN-ACA-008).
    attendance: Tally


def _performance(sections: list[SectionInfo], stage_ids: list[uuid.UUID]) -> Performance:
    by_max: dict[Decimal, list[uuid.UUID]] = defaultdict(list)
    for section_id, scheme in schemes.schemes_for(sections).items():
        by_max[scheme.max_value].append(section_id)
    points: dict[uuid.UUID, Decimal] = defaultdict(Decimal)
    counts: Counter[uuid.UUID] = Counter()
    # O banco soma por aluno; aqui só se juntam escalas diferentes (nota até 10, até 100).
    for maximum, ids in by_max.items():
        members = active_members(ids)
        rows = (
            StageResult.objects.filter(
                grading_period_id__in=stage_ids, closed_at__isnull=False, final_average__isnull=False,
                section_enrollment_id__in=members.values("id"),
            )
            .annotate(owner=Subquery(members.filter(id=OuterRef("section_enrollment_id")).values("enrollment_id")))
            .values("owner").annotate(total=Sum("final_average"), items=Count("id"))
            .values_list("owner", "total", "items")
        )  # fmt: skip
        for owner, total, items in rows:
            points[owner] += total * 100 / maximum
            counts[owner] += items
    averages = [points[owner] / n for owner, n in counts.items()]
    bands = [0] * (len(BANDS) + 1)
    for value in averages:
        bands[next((i for i, floor in enumerate(BANDS) if value >= floor), len(BANDS))] += 1
    mean = (sum(averages, ZERO) / len(averages)).quantize(Decimal("0.1")) if averages else None
    return Performance(mean, bands)


def charts(unit_ids: set[uuid.UUID]) -> Charts:
    """Desempenho e frequência das unidades nos períodos letivos em andamento.

    Soma toda a chamada do ano (milhões de linhas em uma escola grande), então o resultado vale por
    ``CHARTS_SECONDS``. A chave leva as unidades do perfil, e o cache já é separado por instituição.
    """
    scope = hashlib.sha256(",".join(sorted(map(str, unit_ids))).encode()).hexdigest()
    found: Charts | None = cache.get(f"academic:charts:{scope}")
    if found is None:
        found = _charts(unit_ids)
        cache.set(f"academic:charts:{scope}", found, CHARTS_SECONDS)
    return found


def _charts(unit_ids: set[uuid.UUID]) -> Charts:
    periods = [p.id for p in running_periods() if p.unit_id in unit_ids]
    sections = sections_in(list(unit_ids), periods)
    stages = [s.id for p in periods for s in period_stages(p) if not s.is_final_assessment]
    totals = Attendance.objects.filter(
        lesson__section_id__in=[s.id for s in sections if s.counts_for_attendance]
    ).aggregate(
        given=Sum("lesson__class_hours"), absent=Sum("absent_hours"),
        justified=Sum("absent_hours", filter=Q(status=Attendance.Status.JUSTIFIED)),
    )  # fmt: skip
    attendance = Tally(**{name: value or ZERO for name, value in totals.items()})
    return Charts(_performance(sections, stages), attendance)
