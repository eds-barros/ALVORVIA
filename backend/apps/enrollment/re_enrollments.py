"""Rematrícula (HU-MAT-004, RF-MAT-007): campanha da unidade e pedido do responsável no portal.

O pedido cria uma matrícula pendente do tipo rematrícula, com a vaga reservada; documentos,
contrato e efetivação seguem as regras já existentes (RN-MAT-006). O débito só impede o pedido
online (RN-MAT-003); nada aqui restringe documentos, provas ou boletim (RN-MAT-004).
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.core.ports import PlanOffer, academic_outcome, financial_standing, payment_plans
from apps.curriculum.interfaces import ClassGroupInfo, class_groups_for, level_steps
from apps.documents.interfaces import Download, UploadedFile
from apps.enrollment import contracts, requirements, services
from apps.enrollment.models import HOLDS_SEAT, Contract, Enrollment, ReEnrollmentCampaign
from apps.institution.interfaces import period_info, period_names, resolve_parameter
from apps.people.interfaces import person_for_user, portal_students, student_infos, submit_document

CLOSED = "closed"
RESUBMITTABLE = ("missing", "rejected", "expired")


def _invalid(name: str, message: str) -> DomainError:
    return DomainError(message, code="validation_error", errors={name: [message]})


def _audit(action: str, campaign: ReEnrollmentCampaign, changes: dict[str, list[str | None]]) -> None:
    record(
        action, entity_type=ReEnrollmentCampaign._meta.label, entity_id=campaign.id, unit_id=campaign.unit_id,
        changes=changes,
    )  # fmt: skip


def campaign_state(campaign: ReEnrollmentCampaign, today: date | None = None) -> str:
    """``scheduled``, ``open`` ou ``closed``."""
    today = today or timezone.localdate()
    if campaign.closed_at is not None or today > campaign.closes_on:
        return "closed"
    return "scheduled" if today < campaign.opens_on else "open"


# ------------------------------------------------------------------ campanha


@dataclass(frozen=True, slots=True)
class CampaignInput:
    unit_id: uuid.UUID
    from_period_id: uuid.UUID
    to_period_id: uuid.UUID
    opens_on: date
    closes_on: date


def _window(opens_on: date, closes_on: date) -> None:
    if closes_on < opens_on:
        raise _invalid("closes_on", "O encerramento deve ser igual ou posterior à abertura.")
    if closes_on < timezone.localdate():
        raise _invalid("closes_on", "O encerramento já passou.")


@transaction.atomic
def create_campaign(data: CampaignInput) -> ReEnrollmentCampaign:
    origin, target = period_info(data.from_period_id), period_info(data.to_period_id)
    if origin is None or origin.unit_id != data.unit_id or origin.education_level != "basic":
        raise _invalid("from_period_id", "Escolha um período da educação básica desta unidade.")
    if target is None or target.unit_id != data.unit_id or target.education_level != "basic":
        raise _invalid("to_period_id", "Escolha um período da educação básica desta unidade.")
    if target.status == CLOSED or target.start_date <= origin.start_date:
        raise _invalid("to_period_id", "O período de destino precisa estar aberto e começar depois do atual.")
    _window(data.opens_on, data.closes_on)
    try:
        with transaction.atomic():
            campaign: ReEnrollmentCampaign = ReEnrollmentCampaign.objects.create(
                unit_id=data.unit_id, from_period_id=data.from_period_id, to_period_id=data.to_period_id,
                opens_on=data.opens_on, closes_on=data.closes_on,
            )  # fmt: skip
    except IntegrityError as exc:
        raise ConflictError("Já há uma campanha para este período.", code="campaign_exists") from exc
    _audit(AuditAction.CREATE, campaign, {"window": [None, f"{data.opens_on}/{data.closes_on}"]})
    return campaign


def _locked_open(campaign_id: uuid.UUID) -> ReEnrollmentCampaign:
    campaign: ReEnrollmentCampaign | None = (
        ReEnrollmentCampaign.objects.select_for_update().filter(id=campaign_id).first()
    )
    if campaign is None:
        raise NotFoundError("Campanha não encontrada.", code="campaign_not_found")
    if campaign.closed_at is not None:
        raise ConflictError("A campanha já foi encerrada.", code="campaign_closed")
    return campaign


@transaction.atomic
def update_window(campaign_id: uuid.UUID, opens_on: date, closes_on: date) -> ReEnrollmentCampaign:
    _window(opens_on, closes_on)
    campaign = _locked_open(campaign_id)
    before = f"{campaign.opens_on}/{campaign.closes_on}"
    campaign.opens_on, campaign.closes_on = opens_on, closes_on
    campaign.save(update_fields=["opens_on", "closes_on", "updated_at"])
    _audit(AuditAction.UPDATE, campaign, {"window": [before, f"{opens_on}/{closes_on}"]})
    return campaign


@transaction.atomic
def close_campaign(campaign_id: uuid.UUID) -> ReEnrollmentCampaign:
    """Encerra antes do prazo. As rematrículas já pedidas seguem normalmente."""
    campaign = _locked_open(campaign_id)
    campaign.closed_at = timezone.now()
    campaign.save(update_fields=["closed_at", "updated_at"])
    _audit(AuditAction.UPDATE, campaign, {"state": ["open", "closed"]})
    return campaign


# ------------------------------------------------------------------ acompanhamento


@dataclass(frozen=True, slots=True)
class Candidate:
    """Aluno do período atual e a situação da rematrícula dele.

    ``confirmed``, ``requested``, ``blocked_debt``, ``no_class`` (última série ou série seguinte
    sem turma aberta) ou ``not_started``.
    """

    origin: Enrollment
    situation: str
    level_name: str
    renewal: Enrollment | None
    groups: list[ClassGroupInfo] = field(default_factory=list)


def _overdue(unit_id: uuid.UUID, student_ids: set[uuid.UUID]) -> set[uuid.UUID]:
    port = financial_standing()
    if port is None or not resolve_parameter("enrollment.block_re_enrollment_with_debt", unit_id):
        return set()
    return port.overdue_students(student_ids)


def candidates(campaign: ReEnrollmentCampaign, student_ids: Iterable[uuid.UUID] | None = None) -> list[Candidate]:
    """Alunos que podem se rematricular, com a situação e as turmas da série seguinte."""
    origins = Enrollment.objects.filter(
        unit_id=campaign.unit_id, academic_period_id=campaign.from_period_id, status__in=services.RENEWABLE
    )
    renewed = Enrollment.objects.filter(
        unit_id=campaign.unit_id, academic_period_id=campaign.to_period_id, status__in=HOLDS_SEAT
    )
    if student_ids is not None:
        origins = origins.filter(student_id__in=list(student_ids))
        renewed = renewed.filter(student_id__in=list(student_ids))
    else:
        # Campanha inteira (milhares de linhas): só as colunas usadas na situação.
        origins = origins.only("student_id", "level_id", "program_id")
        renewed = renewed.only("student_id", "status")
    rows = list(origins)
    ids = {e.student_id for e in rows}
    renewals = {e.student_id: e for e in renewed}
    groups: dict[tuple[uuid.UUID, int], list[ClassGroupInfo]] = defaultdict(list)
    for group in class_groups_for(campaign.unit_id, campaign.to_period_id):
        groups[group.program_id, group.level_sequence].append(group)
    levels = level_steps({e.level_id for e in rows})
    overdue = _overdue(campaign.unit_id, ids)
    outcome = academic_outcome()
    retained = outcome.retained_enrollments({e.id for e in rows}) if outcome else set()
    result = []
    for origin in rows:
        sequence, level_name = levels.get(origin.level_id, (0, ""))
        # Sem resultado publicado, a série seguinte é uma proposta. Com reprovação, o aluno repete a série.
        target = sequence if origin.id in retained else sequence + 1
        targets = groups.get((origin.program_id, target), [])
        renewal = renewals.get(origin.student_id)
        if renewal is not None:
            situation = "requested" if renewal.status == Enrollment.Status.PENDING else "confirmed"
        elif origin.student_id in overdue:
            situation = "blocked_debt"
        else:
            situation = "not_started" if targets else "no_class"
        result.append(Candidate(origin, situation, level_name, renewal, targets))
    return result


def summary(rows: list[Candidate]) -> dict[str, int]:
    counts = Counter(row.situation for row in rows)
    keys = ("not_started", "requested", "confirmed", "blocked_debt", "no_class")
    return {"eligible": len(rows), **{key: counts.get(key, 0) for key in keys}}


# ------------------------------------------------------------------ portal


@dataclass(frozen=True, slots=True)
class PortalOffer:
    campaign: ReEnrollmentCampaign
    candidate: Candidate
    student_name: str
    period_name: str
    is_open: bool


def _renewable_students(user_id: uuid.UUID) -> dict[uuid.UUID, str]:
    """Alunos que o usuário pode rematricular: é o responsável financeiro ou o próprio aluno maior."""
    students = portal_students(user_id, timezone.localdate())
    infos = student_infos({s.student_id for s in students})
    return {
        s.student_id: s.name
        for s in students
        if s.is_financial or (s.relationship == "self" and s.student_id in infos and not infos[s.student_id].is_minor)
    }


def portal_offers(user_id: uuid.UUID) -> list[PortalOffer]:
    """Rematrículas abertas para os alunos do usuário e as já pedidas por ele."""
    students = _renewable_students(user_id)
    if not students:
        return []
    person_id = person_for_user(user_id)
    offers = []
    campaigns = list(ReEnrollmentCampaign.objects.order_by("-opens_on"))
    names = period_names({c.to_period_id for c in campaigns})
    shown: set[tuple[uuid.UUID, uuid.UUID]] = set()
    for campaign in campaigns:
        is_open = campaign_state(campaign) == "open"
        for row in candidates(campaign, students):
            key = (row.origin.student_id, campaign.to_period_id)
            mine = row.renewal is not None and row.renewal.financial_guardian_id == person_id
            if key in shown or not (is_open or (mine and row.situation == "requested")):
                continue
            shown.add(key)
            offers.append(
                PortalOffer(
                    campaign, row, students[row.origin.student_id], names.get(campaign.to_period_id, ""), is_open
                )
            )
    return offers


def plan_offers(groups: Iterable[ClassGroupInfo]) -> dict[uuid.UUID, list[PlanOffer]]:
    """Planos de pagamento de cada turma (RF-POR-005). Vazio sem o Financeiro ou sem plano para a série."""
    port = payment_plans()
    if port is None:
        return {}
    scopes: dict[tuple[uuid.UUID, uuid.UUID], list[ClassGroupInfo]] = {}
    for group in groups:
        scopes.setdefault((group.unit_id, group.academic_period_id), []).append(group)
    result = {}
    for (unit_id, period_id), items in scopes.items():
        found = port.offers(unit_id, period_id, {g.level_id for g in items})
        result.update({g.id: found.get(g.level_id, []) for g in items})
    return result


@dataclass(frozen=True, slots=True)
class PlanChoice:
    """Plano escolhido e a versão que a família viu na tela."""

    plan_id: uuid.UUID
    version: str


def _chosen_plan(group: ClassGroupInfo, choice: PlanChoice | None) -> uuid.UUID | None:
    """Confere a escolha com o plano travado: o que a família aceitou é o que será cobrado."""
    port = payment_plans()
    if port is not None and choice is not None:
        port.lock(choice.plan_id)
    offers = plan_offers([group]).get(group.id, [])
    if choice is None:
        if offers:
            raise _invalid("payment_plan_id", "Escolha o plano de pagamento.")
        return None
    if not any(o.id == choice.plan_id and o.version == choice.version for o in offers):
        raise ConflictError(
            "As condições de pagamento mudaram. Confira os valores e peça de novo.", code="payment_plan_changed"
        )
    return choice.plan_id


def request_renewal(
    user_id: uuid.UUID, student_id: uuid.UUID, class_group_id: uuid.UUID, choice: PlanChoice | None = None
) -> Enrollment:
    """Pedido do responsável: reserva a vaga e, se possível, já envia o contrato para assinatura."""
    offer = next((o for o in portal_offers(user_id) if o.is_open and o.candidate.origin.student_id == student_id), None)
    person_id = person_for_user(user_id)
    if offer is None or person_id is None:
        raise NotFoundError("Não há rematrícula aberta para este aluno.", code="re_enrollment_not_open")
    row = offer.candidate
    if row.situation == "blocked_debt":
        raise ConflictError(
            "Há parcela vencida em aberto. Fale com a escola para regularizar e liberar a rematrícula.",
            code="re_enrollment_blocked_debt",
        )
    group = next((g for g in row.groups if g.id == class_group_id), None)
    if group is None:
        raise _invalid("class_group_id", "Escolha uma das turmas oferecidas.")
    with transaction.atomic():
        plan_id = _chosen_plan(group, choice)
        enrollment = services.create_enrollment(
            services.EnrollmentInput(
                student_id=student_id, class_group_id=class_group_id, financial_guardian_id=person_id,
                notes="Rematrícula pedida pelo portal.", payment_plan_id=plan_id,
            ),
            can_override_capacity=False,
        )  # fmt: skip
        _try_contract(enrollment)
    return enrollment


def _try_contract(enrollment: Enrollment) -> None:
    """Gera o contrato eletrônico na hora. Sem modelo, provedor ou e-mail, a Secretaria assume."""
    if not resolve_parameter("enrollment.require_contract", enrollment.unit_id):
        return
    try:
        contracts.create_contract(enrollment.id, electronic=True)
    except DomainError:
        return


def _own_enrollment(user_id: uuid.UUID, enrollment_id: uuid.UUID) -> Enrollment:
    """Matrícula em que o usuário é o responsável financeiro e ainda tem acesso ao aluno."""
    person_id = person_for_user(user_id)
    enrollment: Enrollment | None = None
    if person_id is not None:
        enrollment = Enrollment.objects.filter(
            id=enrollment_id, financial_guardian_id=person_id, student_id__in=list(_renewable_students(user_id))
        ).first()
    if enrollment is None:
        raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
    return enrollment


@transaction.atomic
def send_document(
    user_id: uuid.UUID, enrollment_id: uuid.UUID, requirement_id: uuid.UUID, upload: UploadedFile
) -> None:
    """Documento que falta na matrícula pendente, enviado pelo responsável."""
    own = _own_enrollment(user_id, enrollment_id)
    enrollment = Enrollment.objects.select_for_update().get(id=own.id)
    if enrollment.status != Enrollment.Status.PENDING:
        raise ConflictError("A matrícula não está mais pendente.", code="enrollment_not_pending")
    row = next((d for d in requirements.document_statuses(enrollment) if d.requirement_id == requirement_id), None)
    if row is None:
        raise NotFoundError("Documento não encontrado.", code="requirement_not_found")
    if row.status not in RESUBMITTABLE:
        raise ConflictError("Este documento já foi entregue.", code="requirement_already_sent")
    submit_document(row.person_id, row.kind, upload)


def contract_link(user_id: uuid.UUID, enrollment_id: uuid.UUID) -> Download:
    contract = (
        _own_enrollment(user_id, enrollment_id)
        .contracts.filter(status__in=(Contract.Status.SENT, Contract.Status.SIGNED))
        .order_by("-created_at")
        .first()
    )
    if contract is None:
        raise NotFoundError("Contrato não disponível.", code="contract_not_found")
    return contracts.contract_download(contract.id)
