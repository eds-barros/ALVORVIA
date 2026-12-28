"""Ocorrências no relatório do titular e na eliminação (ADR-0044, ADR-0054)."""

from __future__ import annotations

from apps.core.personal_data import DataSubject, Erased, PersonalDataSource, Section, table
from apps.pedagogical.models import Occurrence, OccurrenceAcknowledgement

Status = Occurrence.Status
ERASED = "Eliminado a pedido do titular."


class PedagogicalData(PersonalDataSource):
    name = "pedagogical"
    order = 45

    def collect(self, subject: DataSubject) -> list[Section]:
        """Só o que foi comunicado: o relato interno pode identificar outros alunos."""
        if subject.student_id is None:
            return []
        found = Occurrence.objects.filter(
            student_id=subject.student_id, status__in=(Status.PUBLISHED, Status.CANCELLED)
        ).select_related("type")
        return [
            table(
                "Ocorrências", ["Data", "Tipo", "Medida", "Texto comunicado", "Situação"],
                [
                    (o.occurred_on, o.type.name, o.get_measure_display(), o.family_message, o.get_status_display())
                    for o in found.order_by("occurred_on")
                ],
            ),
        ]  # fmt: skip

    def review_notes(self, subject: DataSubject) -> list[str]:
        if subject.student_id and Occurrence.objects.filter(student_id=subject.student_id).exists():
            return [
                "Há ocorrências com relato interno, fora do relatório porque pode citar outras pessoas. "
                "Avalie se algum trecho deve ser entregue."
            ]
        return []

    def erase(self, subject: DataSubject, reason: str) -> Erased:
        """Apaga os textos e mantém data, tipo e medida, sem o conteúdo (prazo de guarda: A VALIDAR)."""
        if subject.student_id is None:
            return Erased()
        mine = Occurrence.objects.filter(student_id=subject.student_id)
        updated = mine.update(description=ERASED, closed_reason="")
        mine.exclude(family_message="").update(family_message=ERASED)
        OccurrenceAcknowledgement.objects.filter(occurrence__student_id=subject.student_id).update(note="")
        if not updated:
            return Erased()
        return Erased(["Relatos e textos das ocorrências"], ["Data, tipo e medida das ocorrências"])
