"""Contrato da matrícula: geração, envio, assinatura e cancelamento (RF-MAT-006, HU-MAT-003).

Chamadas ao provedor acontecem só nas tarefas (``apps.enrollment.tasks``). O webhook apenas avisa
que algo mudou: a situação é sempre lida do provedor (``_sync``), o que torna o
processamento idempotente e cobre avisos perdidos.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import ClassVar

import structlog
from django.db import connection, transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.data_classification import DataClass
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.core.ports import PlanOffer, payment_plans
from apps.curriculum.interfaces import class_group_info
from apps.documents.interfaces import (
    Download,
    UploadedFile,
    active_template,
    add_version,
    create_document,
    download_url,
    read_document,
)
from apps.enrollment.adapters.registry import active_config, fake_provider, provider_for
from apps.enrollment.adapters.signature import (
    EnvelopeRequest,
    EnvelopeStatus,
    SignatureError,
    SignerRequest,
)
from apps.enrollment.contract_text import PLAN_FIELDS, fill, plan_values, render_pdf, template_fields
from apps.enrollment.models import Contract, Enrollment
from apps.institution.interfaces import period_info, resolve_parameter, unit_cnpj, unit_names
from apps.people.interfaces import contract_party, student_info
from apps.platform.interfaces import tenant_legal

logger = structlog.get_logger(__name__)

TEMPLATE_CODE = "enrollment_contract"
MAX_ATTEMPTS = 5
CHECK_INTERVAL = timedelta(hours=1)
S = Contract.Status
_CLOSED = {EnvelopeStatus.REFUSED: S.REFUSED, EnvelopeStatus.EXPIRED: S.EXPIRED, EnvelopeStatus.CANCELLED: S.CANCELLED}


@dataclass(frozen=True, kw_only=True)
class ContractSigned(DomainEvent):
    """Contrato assinado: o PDF assinado já está nos documentos do aluno."""

    event_type: ClassVar[str] = "ContractSigned"
    aggregate_type: ClassVar[str] = "enrollment.Contract"
    enrollment_id: uuid.UUID
    student_id: uuid.UUID
    document_id: uuid.UUID


def _audit(contract: Contract, before: str | None, reason: str = "") -> None:
    record(
        AuditAction.UPDATE if before else AuditAction.CREATE,
        entity_type=Contract._meta.label,
        entity_id=contract.id,
        unit_id=contract.enrollment.unit_id,
        changes={"status": [before, contract.status], "provider": [None, contract.provider]},
        reason=reason,
    )


def get_contract(contract_id: uuid.UUID, *, lock: bool = False) -> Contract:
    qs = Contract.objects.select_related("enrollment")
    if lock:
        qs = qs.select_for_update(of=("self",))
    contract: Contract | None = qs.filter(id=contract_id).first()
    if contract is None:
        raise NotFoundError("Contrato não encontrado.", code="contract_not_found")
    return contract


def current_tenant_id() -> uuid.UUID:
    return uuid.UUID(str(connection.tenant.id))  # type: ignore[attr-defined]


def _cnpj(value: str) -> str:
    v = value
    return f"{v[:2]}.{v[2:5]}.{v[5:8]}/{v[8:12]}-{v[12:]}" if len(v) == 14 else v  # noqa: PLR2004


def _cpf(value: str) -> str:
    v = value
    return f"{v[:3]}.{v[3:6]}.{v[6:9]}-{v[9:]}" if len(v) == 11 else v  # noqa: PLR2004


def electronic_signer(enrollment: Enrollment) -> dict[str, object] | None:
    """Quem vai receber o contrato eletrônico, para conferir antes do envio."""
    if enrollment.status != Enrollment.Status.PENDING:
        return None
    party = contract_party(enrollment.financial_guardian_id)
    if party is None:
        return None
    return {"person_id": enrollment.financial_guardian_id, "name": party.full_name, "email": party.email}


def _values(enrollment: Enrollment) -> dict[str, str]:
    student = student_info(enrollment.student_id)
    group = class_group_info(enrollment.class_group_id) if enrollment.class_group_id else None
    period = period_info(enrollment.academic_period_id)
    signer = contract_party(enrollment.financial_guardian_id)
    pupil = contract_party(student.person_id) if student else None
    if student is None or signer is None or pupil is None:
        raise DomainError("O cadastro do aluno ou do responsável não está disponível.", code="contract_data_missing")
    legal_name, tenant_cnpj = tenant_legal(current_tenant_id())
    return {
        "instituicao_razao_social": legal_name,
        "instituicao_cnpj": _cnpj(unit_cnpj(enrollment.unit_id) or tenant_cnpj),
        "unidade_nome": unit_names([enrollment.unit_id]).get(enrollment.unit_id, ""),
        "aluno_nome": pupil.full_name,
        "aluno_ra": student.registration_number,
        "aluno_nascimento": f"{pupil.birth_date:%d/%m/%Y}" if pupil.birth_date else "",
        "responsavel_nome": signer.full_name,
        "responsavel_cpf": _cpf(signer.cpf),
        "responsavel_email": signer.email,
        "responsavel_telefone": signer.phone,
        "responsavel_endereco": signer.address,
        "curso": group.program_name if group else "",
        "serie": group.level_name if group else "",
        "turma": group.name if group else "",
        "periodo": period.name if period else "",
        "data": f"{timezone.localdate():%d/%m/%Y}",
    }


def _fixed_plan(enrollment: Enrollment) -> PlanOffer | None:
    """Plano citado no contrato. Sem escolha, o principal da série passa a ser o da matrícula.

    Sem isso, o Financeiro poderia mudar os valores entre a assinatura e a geração das parcelas.
    """
    port = payment_plans()
    if port is None:
        return None
    if enrollment.payment_plan_id is None:
        found = port.offers(enrollment.unit_id, enrollment.academic_period_id, {enrollment.level_id})
        main = next((o for o in found.get(enrollment.level_id, []) if o.is_main), None)
        if main is None:
            return None
        port.lock(main.id)
        enrollment.payment_plan_id = main.id
        enrollment.save(update_fields=["payment_plan_id", "updated_at"])
        record(
            AuditAction.UPDATE, entity_type=Enrollment._meta.label, entity_id=enrollment.id,
            unit_id=enrollment.unit_id, changes={"payment_plan_id": [None, str(main.id)]},
        )  # fmt: skip
    return port.offer(enrollment.payment_plan_id)


@transaction.atomic
def create_contract(enrollment_id: uuid.UUID, *, electronic: bool) -> Contract:
    """Gera o PDF do modelo vigente. Eletrônico entra na fila de envio; em papel aguarda o anexo."""
    enrollment = Enrollment.objects.select_for_update().filter(id=enrollment_id).first()
    if enrollment is None:
        raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
    if enrollment.status != Enrollment.Status.PENDING:
        raise ConflictError("Só matrículas pendentes recebem contrato.", code="enrollment_not_pending")
    if enrollment.contracts.filter(status__in=Contract.CURRENT).exists():
        raise ConflictError("A matrícula já tem um contrato. Cancele-o para gerar outro.", code="contract_exists")
    template = active_template(TEMPLATE_CODE)
    if template is None:
        raise DomainError("Publique o modelo de contrato antes de gerar.", code="contract_template_missing")
    config = active_config() if electronic else None
    if electronic and config is None:
        raise DomainError(
            "A assinatura eletrônica não está configurada. Use a assinatura em papel.",
            code="signature_provider_missing",
        )
    values = _values(enrollment)
    if template_fields(template.body) & PLAN_FIELDS:
        values |= plan_values(_fixed_plan(enrollment))
    if electronic and not values["responsavel_email"]:
        raise DomainError("O responsável financeiro não tem e-mail cadastrado.", code="contract_signer_email_missing")
    pdf = render_pdf(
        template.title,
        fill(template.body, values),
        signer_name="" if electronic else values["responsavel_nome"],
        footer=f"RA {values['aluno_ra']} · modelo v{template.version}",
    )
    document = create_document(
        owner_type="people.Student",
        owner_id=enrollment.student_id,
        category="contract",
        title=f"{template.title} · {values['periodo']}",
        upload=UploadedFile(f"contrato-{values['aluno_ra']}.pdf", pdf),
        data_class=DataClass.RESTRICTED,
    )
    now = timezone.now()
    contract: Contract = Contract.objects.create(
        enrollment=enrollment,
        template_id=template.id,
        template_version=template.version,
        document_id=document.id,
        document_sha256=hashlib.sha256(pdf).hexdigest(),
        signer_person_id=enrollment.financial_guardian_id,
        provider=config.provider if config else Contract.MANUAL,
        status=S.QUEUED if electronic else S.SENT,
        next_attempt_at=now if electronic else None,
        sent_at=None if electronic else now,
    )
    _audit(contract, None)
    if electronic:
        _schedule(contract.id)
    return contract


def _schedule(contract_id: uuid.UUID) -> None:
    from apps.enrollment.tasks import process_contract

    transaction.on_commit(lambda: process_contract.delay(str(contract_id)))


# ------------------------------------------------------------------ tarefas (chamadas ao provedor)


@transaction.atomic
def process(contract_id: uuid.UUID) -> str:
    """Próximo passo do contrato no provedor: enviar, consultar ou cancelar. Devolve a situação."""
    contract = get_contract(contract_id, lock=True)
    if contract.provider == Contract.MANUAL:
        return contract.status
    if contract.provider_cancel_pending:
        _cancel_at_provider(contract)
    elif contract.status == S.QUEUED:
        _send(contract)
    elif contract.status == S.SENT:
        _sync(contract)
    return contract.status


def _backoff(contract: Contract, exc: Exception) -> None:
    contract.attempts += 1
    contract.last_error = type(exc).__name__
    contract.next_attempt_at = timezone.now() + timedelta(minutes=2**contract.attempts)
    logger.warning("contract.provider_failed", contract_id=str(contract.id), error=contract.last_error)


def _send(contract: Contract) -> None:
    signer = contract_party(contract.signer_person_id)
    days = int(resolve_parameter("enrollment.contract_sign_days", contract.enrollment.unit_id))
    expires_at = timezone.now() + timedelta(days=days)
    try:
        if signer is None or not signer.email:
            raise SignatureError("Signatário sem e-mail.")
        envelope = provider_for(contract.provider).create_envelope(
            EnvelopeRequest(
                external_ref=str(contract.id),
                document_name=f"contrato-{contract.id}.pdf",
                document=read_document(contract.document_id, version=1),
                signers=(SignerRequest(signer.full_name, signer.email, 1, phone=signer.phone),),
                expires_at=expires_at,
            )
        )
    except Exception as exc:  # indisponibilidade do provedor: nova tentativa com espera crescente
        _backoff(contract, exc)
        if contract.attempts >= MAX_ATTEMPTS:
            contract.status = S.FAILED
            contract.next_attempt_at = None
            _audit(contract, S.QUEUED)
        contract.save()
        return
    contract.external_id = envelope.envelope_id
    contract.status = S.SENT
    contract.sent_at = timezone.now()
    contract.expires_at = expires_at
    contract.attempts = 0
    contract.last_error = ""
    contract.next_attempt_at = timezone.now() + CHECK_INTERVAL
    contract.save()
    _audit(contract, S.QUEUED)


def _sync(contract: Contract) -> None:
    contract.next_attempt_at = timezone.now() + CHECK_INTERVAL
    try:
        with transaction.atomic():
            provider = provider_for(contract.provider)
            envelope = provider.get_envelope(contract.external_id)
            if envelope.status == EnvelopeStatus.COMPLETED:
                if envelope.document_sha256 != contract.document_sha256:
                    raise SignatureError("O documento assinado não é o enviado.")
                artifacts = provider.download(contract.external_id)
                # A data é a da última assinatura; a consulta pode acontecer bem depois.
                signed_at = max((s.signed_at for s in envelope.signers if s.signed_at), default=None)
                upload = UploadedFile(f"contrato-assinado-{contract.id}.pdf", artifacts.signed_pdf)
                _finish(contract, upload, signed_at)
                contract.evidence = json.loads(json.dumps(artifacts.evidence, default=str))
            elif envelope.status in _CLOSED:
                contract.status = _CLOSED[envelope.status]
                contract.next_attempt_at = None
                _audit(contract, S.SENT)
            elif contract.expires_at and contract.expires_at <= timezone.now():
                # Nem todo provedor encerra o que venceu (a ZapSign mantém "pendente"): encerra-se nos dois lados.
                provider.cancel_envelope(contract.external_id)
                contract.status = S.EXPIRED
                contract.next_attempt_at = None
                _audit(contract, S.SENT)
    except Exception as exc:  # a varredura consulta de novo; o contrato segue aguardando
        contract.refresh_from_db()
        contract.last_error = type(exc).__name__
        contract.next_attempt_at = timezone.now() + CHECK_INTERVAL
        logger.warning("contract.sync_failed", contract_id=str(contract.id), error=contract.last_error)
    contract.save()


def _cancel_at_provider(contract: Contract) -> None:
    provider = provider_for(contract.provider)
    try:
        if provider.get_envelope(contract.external_id).status == EnvelopeStatus.SENT:
            provider.cancel_envelope(contract.external_id)
        contract.provider_cancel_pending = False
        contract.next_attempt_at = None
    except Exception as exc:
        _backoff(contract, exc)
        if contract.attempts >= MAX_ATTEMPTS:
            contract.provider_cancel_pending = False
            contract.next_attempt_at = None
            logger.error("contract.provider_cancel_abandoned", contract_id=str(contract.id))
    contract.save()


def due_contracts(limit: int = 200) -> list[uuid.UUID]:
    """Contratos com envio, consulta ou cancelamento vencido (varredura periódica)."""
    qs = Contract.objects.filter(next_attempt_at__lte=timezone.now()).order_by("next_attempt_at")
    return list(qs.values_list("id", flat=True)[:limit])


def _finish(contract: Contract, upload: UploadedFile, signed_at: datetime | None = None) -> None:
    before = contract.status
    add_version(contract.document_id, upload)
    contract.status = S.SIGNED
    contract.signed_at = signed_at or timezone.now()
    contract.next_attempt_at = None
    contract.last_error = ""
    contract.save()
    _audit(contract, before)
    publish(
        ContractSigned(
            aggregate_id=contract.id,
            enrollment_id=contract.enrollment_id,
            student_id=contract.enrollment.student_id,
            document_id=contract.document_id,
        )
    )


# ------------------------------------------------------------------ ações da secretaria


def _locked_pending(contract_id: uuid.UUID) -> Contract:
    enrollment_id = get_contract(contract_id).enrollment_id
    enrollment = Enrollment.objects.select_for_update().get(id=enrollment_id)
    if enrollment.status != Enrollment.Status.PENDING:
        raise ConflictError("A matrícula não está mais pendente.", code="enrollment_not_pending")
    return get_contract(contract_id, lock=True)


@transaction.atomic
def sign_on_paper(contract_id: uuid.UUID, upload: UploadedFile) -> Contract:
    """Registra o contrato assinado em papel com o arquivo digitalizado (contingência, ADR-0018)."""
    contract = _locked_pending(contract_id)
    if contract.provider != Contract.MANUAL or contract.status != S.SENT:
        raise ConflictError("Este contrato não aguarda assinatura em papel.", code="contract_not_manual")
    _finish(contract, upload)
    return contract


@transaction.atomic
def resend(contract_id: uuid.UUID) -> Contract:
    contract = _locked_pending(contract_id)
    if contract.status != S.FAILED:
        raise ConflictError("Só contratos com falha no envio podem ser reenviados.", code="contract_not_failed")
    contract.status = S.QUEUED
    contract.attempts = 0
    contract.next_attempt_at = timezone.now()
    contract.save()
    _audit(contract, S.FAILED)
    _schedule(contract.id)
    return contract


def _cancel(contract: Contract, reason: str) -> None:
    before = contract.status
    contract.status = S.CANCELLED
    contract.cancel_reason = reason
    contract.provider_cancel_pending = before == S.SENT and bool(contract.external_id)
    contract.next_attempt_at = timezone.now() if contract.provider_cancel_pending else None
    contract.attempts = 0
    contract.save()
    _audit(contract, before, reason)
    if contract.provider_cancel_pending:
        _schedule(contract.id)


@transaction.atomic
def cancel_contract(contract_id: uuid.UUID, reason: str) -> Contract:
    """Cancela o contrato vigente (inclusive assinado por engano) enquanto a matrícula está pendente."""
    contract = _locked_pending(contract_id)
    if contract.status not in Contract.CURRENT:
        raise ConflictError("O contrato já está encerrado.", code="contract_closed")
    _cancel(contract, reason.strip())
    return contract


def cancel_for_enrollment(enrollment: Enrollment, *, keep_signed: bool = False) -> None:
    """Matrícula encerrada: cancela o contrato. Chamar dentro da transação.

    ``keep_signed`` preserva o contrato já assinado (matrícula que chegou a ser efetivada).
    """
    states = [s for s in Contract.CURRENT if not (keep_signed and s == S.SIGNED)]
    for contract in Contract.objects.select_for_update().filter(enrollment=enrollment, status__in=states):
        _cancel(contract, "Matrícula encerrada." if keep_signed else "Matrícula cancelada.")


def contract_download(contract_id: uuid.UUID) -> Download:
    return download_url(get_contract(contract_id).document_id)


# ------------------------------------------------------------------ webhook e simulação local


def receive_webhook(provider: str, body: bytes, headers: Mapping[str, str]) -> bool:
    """Autentica o aviso e agenda a consulta. ``False`` se o envelope não é deste tenant."""
    event = provider_for(provider).parse_webhook(body, headers)
    contract_id = (
        Contract.objects.filter(provider=provider, external_id=event.envelope_id).values_list("id", flat=True).first()
    )
    if contract_id is None:
        return False
    _schedule(contract_id)
    return True


def simulate(contract_id: uuid.UUID, *, refuse: bool) -> None:
    """Faz o papel do signatário no adaptador falso e entrega os webhooks (só dev e testes)."""
    contract = get_contract(contract_id)
    if contract.status != S.SENT:
        raise ConflictError("O contrato não aguarda assinatura.", code="contract_not_sent")
    provider = fake_provider()
    if contract.external_id not in provider.envelopes:  # a API reiniciou e a memória se perdeu
        with transaction.atomic():
            contract = get_contract(contract_id, lock=True)
            provider.by_ref.pop(str(contract.id), None)
            _send(contract)
    signer = provider.get_envelope(contract.external_id).signers[0]
    provider.outbox.clear()
    (provider.refuse if refuse else provider.sign)(contract.external_id, signer.signer_id)
    for body, headers in list(provider.outbox):
        receive_webhook(contract.provider, body, headers)
