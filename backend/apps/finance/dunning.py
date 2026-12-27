"""Régua de cobrança e lembretes manuais (RF-FIN-008, HU-FIN-005, RN-FIN-009, ADR-0042).

Cada responsável recebe uma mensagem por etapa, com todas as parcelas dela. O banco impede repetir a etapa
na mesma parcela e vencimento.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db import IntegrityError, connection, transaction
from django.db.models import Exists, OuterRef, Q, QuerySet
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.communication.interfaces import Category, Notice, notify
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.finance import calc
from apps.finance.models import Charge, DunningNotice, DunningStep, EnrollmentAccount, Installment
from apps.finance.payments import quote_for
from apps.institution.interfaces import resolve_parameter
from apps.people.interfaces import person_user_id, portal_user_ids, student_infos
from apps.platform.interfaces import schema_has_module

MIN_OFFSET, MAX_OFFSET = -30, 90
MAX_STEPS = 10
WEEKEND = timedelta(days=2)
Outcome = DunningNotice.Outcome

SUGGESTED = (
    (-3, "Sua parcela vence em breve", "Este é um lembrete para você se organizar. Confira abaixo:"),
    (0, "Vencimento da sua parcela", "Confira abaixo a data e o valor:"),
    (5, "Parcela em aberto", "Ainda não identificamos o pagamento abaixo:"),
)
DEFAULT_SUBJECT = "Parcela em aberto"
DEFAULT_MESSAGE = "Ainda não identificamos o pagamento abaixo. Se precisar de ajuda, procure a escola."


def _invalid(field: str, message: str) -> DomainError:
    return DomainError(message, code="validation_error", errors={field: [message]})


# ------------------------------------------------------------------------------------------- etapas


@dataclass(frozen=True)
class StepInput:
    offset_days: int
    subject: str
    message: str
    is_active: bool = False


def get_step(step_id: uuid.UUID) -> DunningStep:
    step: DunningStep | None = DunningStep.objects.filter(id=step_id).first()
    if step is None:
        raise NotFoundError("Etapa não encontrada.", code="dunning_step_not_found")
    return step


@transaction.atomic
def save_step(data: StepInput, step: DunningStep | None = None) -> DunningStep:
    subject, message = data.subject.strip(), data.message.strip()
    if not MIN_OFFSET <= data.offset_days <= MAX_OFFSET:
        raise _invalid("offset_days", f"Use de {-MIN_OFFSET} dias antes a {MAX_OFFSET} dias depois do vencimento.")
    if not subject:
        raise _invalid("subject", "Informe o assunto.")
    if not message:
        raise _invalid("message", "Informe a mensagem.")
    others = DunningStep.objects.exclude(id=step.id) if step else DunningStep.objects.all()
    if others.filter(offset_days=data.offset_days).exists():
        raise _invalid("offset_days", "Já existe uma etapa neste dia.")
    if step is None and others.count() >= MAX_STEPS:
        raise DomainError(f"A régua aceita até {MAX_STEPS} etapas.", code="dunning_too_many_steps")
    values = {
        "offset_days": data.offset_days, "subject": subject, "message": message, "is_active": data.is_active,
    }  # fmt: skip
    target = step or DunningStep()
    changes = {
        k: [str(getattr(target, k)) if step else None, str(v)]
        for k, v in values.items()
        if step is None or getattr(target, k) != v
    }
    for key, value in values.items():
        setattr(target, key, value)
    try:
        with transaction.atomic():
            target.save()
    except IntegrityError:  # outro pedido criou a mesma etapa entre a conferência e a gravação
        raise _invalid("offset_days", "Já existe uma etapa neste dia.") from None
    action = AuditAction.UPDATE if step else AuditAction.CREATE
    record(action, entity_type=DunningStep._meta.label, entity_id=target.id, changes=changes)
    return target


@transaction.atomic
def delete_step(step: DunningStep) -> None:
    changes = {"offset_days": [str(step.offset_days), None], "subject": [step.subject, None]}
    record(AuditAction.DELETE, entity_type=DunningStep._meta.label, entity_id=step.id, changes=changes)
    step.delete()


@transaction.atomic
def create_suggested() -> list[DunningStep]:
    """Régua inicial, desligada: a escola confere os textos antes de ativar."""
    exists = ConflictError("A régua já tem etapas.", code="dunning_not_empty")
    if DunningStep.objects.exists():
        raise exists
    try:
        with transaction.atomic():
            return [save_step(StepInput(offset, subject, message)) for offset, subject, message in SUGGESTED]
    except DomainError:  # os textos são válidos: outro pedido, ao mesmo tempo, criou a etapa primeiro
        raise exists from None


# ------------------------------------------------------------------------------------------ horário


@dataclass(frozen=True)
class ContactWindow:
    start_hour: int
    end_hour: int
    weekdays_only: bool

    def is_open(self, now: datetime) -> bool:
        if self.weekdays_only and now.weekday() >= calc.SATURDAY:
            return False
        return self.start_hour <= now.hour < self.end_hour


def contact_window(unit_id: uuid.UUID | None) -> ContactWindow:
    return ContactWindow(
        int(resolve_parameter("finance.dunning_start_hour", unit_id)),
        int(resolve_parameter("finance.dunning_end_hour", unit_id)),
        bool(resolve_parameter("finance.dunning_weekdays_only", unit_id)),
    )


# -------------------------------------------------------------------------------------------- envio


def _collectable() -> QuerySet[Installment]:
    """Parcelas em aberto, fora as que têm pagamento em conferência."""
    review = Charge.objects.filter(installment=OuterRef("pk"), status=Charge.Status.REVIEW)
    return Installment.objects.filter(~Exists(review), status=Installment.Status.OPEN)


def send_due() -> int:
    """Envia as etapas que caem hoje. Devolve quantas mensagens saíram."""
    steps = list(DunningStep.objects.filter(is_active=True))
    if not steps or not schema_has_module(connection.schema_name, "finance"):  # type: ignore[attr-defined]
        return 0
    now = timezone.localtime()
    today = now.date()
    near = Q()
    for step in steps:
        day = today - timedelta(days=step.offset_days)
        near |= Q(due_date__gte=day - calc.CATCH_UP - WEEKEND, due_date__lte=day + WEEKEND)
    items = list(_collectable().filter(near).select_related("account"))
    windows = {u: contact_window(u) for u in {x.account.unit_id for x in items}}
    done: dict[tuple[uuid.UUID, date], int] = {}
    for installment_id, due_date, offset in DunningNotice.objects.filter(
        installment__in=items, offset_days__isnull=False
    ).values_list("installment_id", "due_date", "offset_days"):
        days = int(offset or 0)
        done[installment_id, due_date] = max(days, done.get((installment_id, due_date), days))
    groups: dict[tuple[uuid.UUID, uuid.UUID], list[uuid.UUID]] = {}
    by_id = {s.id: s for s in steps}
    for item in items:
        window = windows[item.account.unit_id]
        if not window.is_open(now):
            continue
        sent = done.get((item.id, item.due_date), MIN_OFFSET - 1)
        ready = [
            s for s in steps
            if s.offset_days > sent
            and calc.is_contact_day(item.due_date, s.offset_days, today, weekdays_only=window.weekdays_only)
        ]  # fmt: skip
        if ready:  # etapa atrasada não sai junto com a seguinte
            groups.setdefault((item.account.payer_person_id, ready[-1].id), []).append(item.id)
    return sum(_send_step(by_id[step_id], payer_id, ids, today) for (payer_id, step_id), ids in groups.items())


@transaction.atomic
def _send_step(step: DunningStep, payer_id: uuid.UUID, ids: list[uuid.UUID], today: date) -> bool:
    items = [
        x
        for x in _locked(ids, skip_locked=True)
        if not DunningNotice.objects.filter(
            installment=x, offset_days__gte=step.offset_days, due_date=x.due_date
        ).exists()
    ]
    return _deliver(payer_id, items, step.subject, step.message, today, step=step) == Outcome.SENT


def _locked(ids: Iterable[uuid.UUID], *, skip_locked: bool = False) -> list[Installment]:
    return list(
        _collectable()
        .select_for_update(of=("self",), skip_locked=skip_locked)
        .select_related("account__plan")
        .filter(id__in=list(ids))
        .order_by("due_date", "sequence")
    )


def _money(value: Decimal) -> str:
    return "R$ " + f"{value:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def _when(due_date: date, today: date) -> str:
    days = (due_date - today).days
    if days == 0:
        return "vence hoje"
    count = f"{abs(days)} dia" if abs(days) == 1 else f"{abs(days)} dias"
    return f"vence em {due_date:%d/%m/%Y}" if days > 0 else f"venceu em {due_date:%d/%m/%Y}, há {count}"


def _body(message: str, items: list[Installment], today: date) -> str:
    names = student_infos({x.account.student_id for x in items})
    lines = [
        f"- {names[x.account.student_id].name}: {x.label}, {_money(quote_for(x, today).total)}, "
        f"{_when(x.due_date, today)}"
        for x in items
    ]
    return (
        f"{message}\n\n" + "\n".join(lines) + "\n\nOs valores são para pagamento hoje. "
        "Veja como pagar no portal, em Financeiro.\n\nSe você já pagou, desconsidere esta mensagem."
    )


def _reachable(payer_id: uuid.UUID, items: list[Installment], today: date) -> tuple[uuid.UUID | None, set[uuid.UUID]]:
    """Usuário de quem paga e os alunos que ele acompanha no portal (RN-CAD-005)."""
    user_id = person_user_id(payer_id)
    if user_id is None:
        return None, set()
    students = {x.account.student_id for x in items}
    return user_id, {s for s in students if user_id in portal_user_ids(s, today)}


def _deliver(
    payer_id: uuid.UUID, items: list[Installment], subject: str, message: str, today: date,
    *, step: DunningStep | None = None, actor_id: uuid.UUID | None = None,
) -> str:  # fmt: skip
    """Envia uma mensagem com as parcelas e registra o resultado de cada uma."""
    if not items:
        return ""
    batch_id = uuid.uuid4()
    user_id, students = _reachable(payer_id, items, today)
    visible = [x for x in items if x.account.student_id in students]
    outcome = Outcome.NO_ACCESS
    if user_id is not None and visible:
        # A tela bloqueada não mostra que é cobrança nem de quem.
        queued = notify(
            {user_id},
            Notice(
                category=Category.BILLING, source_type=DunningNotice._meta.label, source_id=batch_id,
                title=subject, body=_body(message, visible, today),
                push_body="Há uma mensagem da escola para você. Abra o ALVORVIA para ver.",
                url=f"/portal/financeiro/{visible[0].id}" if len(visible) == 1 else "/portal/financeiro",
            ),
        )  # fmt: skip
        outcome = Outcome.SENT if queued else Outcome.MUTED
    DunningNotice.objects.bulk_create(
        DunningNotice(
            step=step, offset_days=step.offset_days if step else None, installment=x, due_date=x.due_date,
            batch_id=batch_id, outcome=outcome if x in visible else Outcome.NO_ACCESS, sent_on=today,
            requested_by=actor_id,
        )
        for x in items
    )  # fmt: skip
    return outcome


@transaction.atomic
def remind(payer_id: uuid.UUID, unit_ids: set[uuid.UUID] | None, *, actor_id: uuid.UUID) -> str:
    """Lembrete manual com todas as parcelas vencidas do responsável; no máximo um por dia."""
    now = timezone.localtime()
    today = now.date()
    accounts = EnrollmentAccount.objects.filter(payer_person_id=payer_id)
    if unit_ids is not None:
        accounts = accounts.filter(unit_id__in=unit_ids)
    # Trava as contas para dois pedidos ao mesmo tempo não virarem duas mensagens.
    ids = [a.id for a in accounts.order_by("id").select_for_update()]
    found = _collectable().filter(account__in=ids, due_date__lt=today).values_list("id", flat=True)
    items = _locked(found)
    if not items:
        raise NotFoundError("Este responsável não tem parcela vencida.", code="payer_without_overdue")
    if not all(contact_window(u).is_open(now) for u in {x.account.unit_id for x in items}):
        raise ConflictError(
            "Fora do horário de contato definido nos Parâmetros. Tente mais tarde.", code="outside_contact_hours"
        )
    if DunningNotice.objects.filter(
        installment__account__payer_person_id=payer_id, sent_on=today, outcome=Outcome.SENT
    ).exists():
        raise ConflictError("Este responsável já recebeu um lembrete hoje.", code="reminder_already_sent")
    delay = (today - items[0].due_date).days
    step = DunningStep.objects.filter(is_active=True, offset_days__gt=0, offset_days__lte=delay).last()
    subject, message = (step.subject, step.message) if step else (DEFAULT_SUBJECT, DEFAULT_MESSAGE)
    outcome = _deliver(payer_id, items, subject, message, today, actor_id=actor_id)
    record(
        AuditAction.CREATE, entity_type=DunningNotice._meta.label, entity_id=payer_id,
        unit_id=items[0].account.unit_id,
        changes={"outcome": [None, outcome], "installments": [None, len(items)]}, reason="Lembrete manual",
    )  # fmt: skip
    return outcome
