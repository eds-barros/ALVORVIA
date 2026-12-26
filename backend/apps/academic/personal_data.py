"""Vida escolar do aluno no relatório do titular (ADR-0044)."""

from __future__ import annotations

import uuid

from apps.academic.models import (
    Attendance,
    CouncilDecision,
    FinalResult,
    PriorStudy,
    Score,
    StageResult,
)
from apps.core.personal_data import DataSubject, Erased, PersonalDataSource, Section, table
from apps.curriculum.interfaces import section_infos
from apps.enrollment.interfaces import enrollment_members, student_enrollments
from apps.institution.interfaces import period_names, period_stages


def _member_ids(student_id: uuid.UUID) -> dict[uuid.UUID, uuid.UUID]:
    """Turma-disciplina de cada vínculo do aluno."""
    enrollments = [e.id for e in student_enrollments([student_id])]
    return {m.id: m.section_id for m in enrollment_members(enrollments)}


class AcademicData(PersonalDataSource):
    name = "academic"
    order = 40

    def collect(self, subject: DataSubject) -> list[Section]:
        if subject.student_id is None:
            return []
        members = _member_ids(subject.student_id)
        infos = section_infos(set(members.values()))
        subjects = {m: infos[s].subject_name if s in infos else "" for m, s in members.items()}
        enrollments = student_enrollments([subject.student_id])
        periods = {e.academic_period_id for e in enrollments}
        stages = {g.id: g.name for p in periods for g in period_stages(p)}
        names = period_names(periods)
        years = {e.id: names.get(e.academic_period_id, "") for e in enrollments}
        mine = {"section_enrollment_id__in": list(members)}
        absences = Attendance.objects.filter(**mine).exclude(absent_hours=0, justification="").select_related("lesson")
        return [
            table(
                "Notas", ["Disciplina", "Avaliação", "Data", "Nota", "Valor", "Dispensado"],
                [
                    (subjects[s.section_enrollment_id], s.assessment.name, s.assessment.date, s.value,
                     s.assessment.max_score, s.is_exempt)
                    for s in Score.objects.filter(**mine)
                    .select_related("assessment")
                    .order_by("assessment__date", "created_at")
                ],
            ),
            table(
                "Resultado das etapas", ["Disciplina", "Etapa", "Média", "Recuperação", "Final", "Conceito", "Parecer"],
                [
                    (subjects[r.section_enrollment_id], stages.get(r.grading_period_id), r.average, r.recovery_score,
                     r.final_average, r.concept, r.report)
                    for r in StageResult.objects.filter(**mine).order_by("created_at")
                ],
            ),
            table(
                "Faltas", ["Data", "Disciplina", "Situação", "Horas-aula", "Justificativa"],
                [
                    (a.lesson.date, subjects[a.section_enrollment_id], a.get_status_display(), a.absent_hours,
                     a.justification)
                    for a in absences.order_by("lesson__date")
                ],
            ),
            table(
                "Resultado final", ["Período", "Disciplina", "Nota final", "Conceito", "Faltas", "Situação"],
                [
                    (years.get(f.result.enrollment_id), f.subject_name, f.final_average, f.concept, f.absent_hours,
                     f.get_status_display())
                    for f in FinalResult.objects.filter(result__student_id=subject.student_id)
                    .select_related("result")
                    .order_by("created_at")
                ],
            ),
            table(
                "Decisões do conselho de classe", ["Período", "Deliberação", "Motivo"],
                [
                    (years.get(d.enrollment_id), d.get_choice_display(), d.reason)
                    for d in CouncilDecision.objects.filter(enrollment_id__in=list(years)).order_by("created_at")
                ],
            ),
            table(
                "Estudos em outras escolas", ["Ano", "Série", "Escola", "Cidade", "UF", "Resultado"],
                [
                    (p.year, p.level_name, p.school_name, p.city, p.state, p.outcome)
                    for p in PriorStudy.objects.filter(student_id=subject.student_id).order_by("year")
                ],
            ),
        ]  # fmt: skip

    def retentions(self, subject: DataSubject) -> list[str]:
        if subject.student_id and (
            _member_ids(subject.student_id) or PriorStudy.objects.filter(student_id=subject.student_id).exists()
        ):
            return ["Notas, frequência, pareceres e resultados (histórico escolar)"]
        return []

    def erase(self, subject: DataSubject, reason: str) -> Erased:
        """A justificativa da falta pode citar saúde e não faz parte do histórico escolar."""
        if subject.student_id is None:
            return Erased()
        rows = Attendance.objects.filter(section_enrollment_id__in=list(_member_ids(subject.student_id)))
        updated = rows.exclude(justification="").update(justification="")
        return Erased(["Justificativas de falta"] if updated else [])
