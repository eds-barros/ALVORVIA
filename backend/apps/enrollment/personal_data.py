"""Dados pessoais das matrículas (ADR-0044)."""

from __future__ import annotations

from django.db.models import Q, QuerySet

from apps.audit.interfaces import AuditAction, record
from apps.core.personal_data import DataSubject, Erased, PersonalDataSource, Section, table
from apps.core.ports import payment_plans
from apps.curriculum.interfaces import class_group_names, level_steps, program_names
from apps.documents.interfaces import purge_document
from apps.enrollment.models import Contract, Enrollment, EnrollmentMovement, PreEnrollment
from apps.institution.interfaces import period_names, unit_names

PS = PreEnrollment.Status


def _pre_enrollments(subject: DataSubject) -> QuerySet[PreEnrollment]:
    match = Q(enrollment__student_id=subject.student_id) if subject.student_id else Q(pk=None)
    if subject.cpf:
        match |= Q(student_cpf=subject.cpf) | Q(guardian_cpf=subject.cpf)
    return PreEnrollment.objects.filter(match)


class EnrollmentData(PersonalDataSource):
    name = "enrollment"
    order = 30

    def collect(self, subject: DataSubject) -> list[Section]:
        sections = []
        items = list(Enrollment.objects.filter(student_id=subject.student_id)) if subject.student_id else []
        if items:
            periods = period_names({e.academic_period_id for e in items})
            units = unit_names({e.unit_id for e in items})
            programs = program_names({e.program_id for e in items})
            levels = level_steps({e.level_id for e in items})
            groups = class_group_names({e.class_group_id for e in items if e.class_group_id})
            port = payment_plans()
            plans = port.names({e.payment_plan_id for e in items if e.payment_plan_id}) if port else {}
            sections.append(
                table(
                    "Matrículas",
                    ["Período", "Unidade", "Curso", "Série", "Turma", "Situação", "Efetivação",
                     "Plano de pagamento", "Observações"],
                    [
                        (
                            periods.get(e.academic_period_id), units.get(e.unit_id), programs.get(e.program_id),
                            levels.get(e.level_id, (0, ""))[1],
                            groups.get(e.class_group_id) if e.class_group_id else "",
                            e.get_status_display(), e.confirmed_at,
                            plans.get(e.payment_plan_id) if e.payment_plan_id else "", e.notes,
                        )
                        for e in sorted(items, key=lambda e: e.created_at)
                    ],
                )
            )  # fmt: skip
            moves = EnrollmentMovement.objects.filter(enrollment__in=items).order_by("effective_date")
            sections.append(
                table(
                    "Movimentações da matrícula", ["Data", "Tipo", "Situação", "Motivo", "Escola de destino"],
                    [
                        (m.effective_date, m.get_kind_display(), m.get_status_display(), m.reason,
                         m.destination_school)
                        for m in moves
                    ],
                )
            )  # fmt: skip
        signed = Contract.objects.filter(signer_person_id=subject.person_id).order_by("created_at")
        sections.append(
            table(
                "Contratos em seu nome", ["Emitido em", "Situação", "Assinado em"],
                [(c.created_at, c.get_status_display(), c.signed_at) for c in signed],
            )
        )  # fmt: skip
        sections.append(
            table(
                "Pré-matrículas", ["Protocolo", "Situação", "Aluno", "Responsável", "Enviada em"],
                [
                    (p.protocol, p.get_status_display(), p.student_name, p.guardian_name, p.submitted_at)
                    for p in _pre_enrollments(subject).order_by("created_at")
                ],
            )
        )  # fmt: skip
        return sections

    def blockers(self, subject: DataSubject) -> list[str]:
        found = []
        if _pre_enrollments(subject).filter(status=PS.SUBMITTED).exists():
            found.append("open_pre_enrollment")
        # O responsável financeiro pode não ter vínculo familiar vigente com o aluno.
        running = (Enrollment.Status.PENDING, Enrollment.Status.ACTIVE, Enrollment.Status.LOCKED)
        if Enrollment.objects.filter(financial_guardian_id=subject.person_id, status__in=running).exists():
            found.append("payer_of_active_enrollment")
        return found

    def retentions(self, subject: DataSubject) -> list[str]:
        found = []
        confirmed = Enrollment.objects.filter(confirmed_at__isnull=False)
        if subject.student_id and confirmed.filter(student_id=subject.student_id).exists():
            found.append("Matrículas e movimentações")
        if Contract.objects.filter(signer_person_id=subject.person_id, signed_at__isnull=False).exists():
            found.append("Contratos assinados, com a trilha de assinatura")
        return found

    def erase(self, subject: DataSubject, reason: str) -> Erased:
        removed = []
        if subject.student_id and (
            Enrollment.objects.filter(student_id=subject.student_id).exclude(notes="").update(notes="")
        ):
            removed.append("Observações da matrícula")
        items = list(_pre_enrollments(subject))
        for item in items:
            for document in item.documents.all():
                purge_document(document.document_id)
            record(AuditAction.DELETE, entity_type=PreEnrollment._meta.label, entity_id=item.id, reason=reason)
            item.delete()
        if items:
            removed.append("Pré-matrículas pela internet")
        return Erased(removed)
