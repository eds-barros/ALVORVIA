"""Dados pessoais do Financeiro (ADR-0044). Os registros são de quem paga, não do aluno (HU-POR-002)."""

from __future__ import annotations

from apps.core.personal_data import DataSubject, PersonalDataSource, Section, money, table
from apps.finance.models import DiscountGrant, DunningNotice, EnrollmentAccount, Installment, Payment
from apps.people.interfaces import student_infos


class FinanceData(PersonalDataSource):
    name = "finance"
    order = 50

    def collect(self, subject: DataSubject) -> list[Section]:
        accounts = EnrollmentAccount.objects.filter(payer_person_id=subject.person_id)
        installments = list(
            Installment.objects.filter(account__in=accounts)
            .select_related("account__plan")
            .order_by("due_date", "sequence")
        )
        if not installments:
            return []
        names = {i: s.name for i, s in student_infos({x.account.student_id for x in installments}).items()}
        enrollments = [a for a in accounts.values_list("enrollment_id", flat=True) if a]
        return [
            table(
                "Parcelas em seu nome",
                ["Aluno", "Parcela", "Vencimento", "Valor", "Desconto", "Situação", "Pago em", "Valor pago"],
                [
                    (names.get(i.account.student_id), i.label, i.due_date, money(i.amount), money(i.discount_amount),
                     i.get_status_display(), i.paid_on, money(i.paid_amount))
                    for i in installments
                ],
            ),
            table(
                "Pagamentos e estornos", ["Data", "Forma", "Total", "Multa", "Juros", "Observação"],
                [
                    (p.paid_on, p.get_method_display(), money(p.amount), money(p.fee_amount),
                     money(p.interest_amount), p.note)
                    for p in Payment.objects.filter(installment__in=installments).order_by("paid_on", "created_at")
                ],
            ),
            table(
                "Bolsas e descontos", ["Aluno", "Tipo", "Percentual", "Situação", "Justificativa"],
                [
                    (names.get(g.student_id), g.discount_type.name, g.percent, g.get_status_display(), g.reason)
                    for g in DiscountGrant.objects.filter(enrollment_id__in=enrollments)
                    .select_related("discount_type")
                    .order_by("created_at")
                ],
            ),
            table(
                "Lembretes de pagamento", ["Data", "Vencimento da parcela", "Resultado"],
                [
                    (n.sent_on, n.due_date, n.get_outcome_display())
                    for n in DunningNotice.objects.filter(installment__in=installments).order_by("sent_on")
                ],
            ),
        ]  # fmt: skip

    def blockers(self, subject: DataSubject) -> list[str]:
        """RN-CAD-007: com parcela em aberto, a escola ainda precisa cobrar e o titular, pagar."""
        due = Installment.objects.filter(
            account__payer_person_id=subject.person_id, status=Installment.Status.OPEN
        )  # fmt: skip
        return ["open_installments"] if due.exists() else []

    def retentions(self, subject: DataSubject) -> list[str]:
        if EnrollmentAccount.objects.filter(payer_person_id=subject.person_id).exists():
            return ["Parcelas, pagamentos e descontos (registro fiscal)"]
        return []
