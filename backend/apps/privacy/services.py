"""Atendimento dos pedidos dos titulares e consentimentos (HU-POR-004, HU-CAD-008, RN-LGPD-002 a 007)."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import asdict, dataclass
from datetime import timedelta
from typing import ClassVar

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.access.interfaces import end_portal_access
from apps.audit.interfaces import AuditAction, record
from apps.core import personal_data
from apps.core.context import get_context
from apps.core.data_classification import DataClass
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.core.tenancy import current_tenant_id
from apps.documents.interfaces import Download, UploadedFile, create_document, download_url, purge_document
from apps.institution.interfaces import resolve_parameter
from apps.people.interfaces import Titular, data_subject, person_for_user, person_names, titulars_for_user
from apps.platform.interfaces import tenant_legal
from apps.privacy import report
from apps.privacy.models import Consent, ConsentTerm, DataSubjectRequest, DataSubjectRequestEvent

Kind = DataSubjectRequest.Kind
Status = DataSubjectRequest.Status
Step = DataSubjectRequestEvent.Kind
RUNNING = (Status.OPEN, Status.IN_PROGRESS)
#: Pedidos respondidos com os arquivos do titular.
WITH_REPORT = (Kind.ACCESS, Kind.PORTABILITY)
#: Pedidos que não se entendem sem o texto do titular.
NEEDS_DETAILS = (Kind.CORRECTION, Kind.INFORMATION)
# Sem 0/O e 1/I/L: o titular pode precisar digitar ou ditar o protocolo.
ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
MIN_TEXT = 10
MIN_TERM = 20


@dataclass(frozen=True, kw_only=True)
class DataSubjectRequestOpened(DomainEvent):
    event_type: ClassVar[str] = "DataSubjectRequestOpened"
    aggregate_type: ClassVar[str] = "privacy.DataSubjectRequest"
    protocol: str
    due_date: object


@dataclass(frozen=True, kw_only=True)
class DataSubjectRequestClosed(DomainEvent):
    event_type: ClassVar[str] = "DataSubjectRequestClosed"
    aggregate_type: ClassVar[str] = "privacy.DataSubjectRequest"
    protocol: str
    requester_user_id: uuid.UUID


def _invalid(field: str, message: str) -> DomainError:
    return DomainError(message, code="validation_error", errors={field: [message]})


def _long_enough(field: str, value: str, message: str, minimum: int = MIN_TEXT) -> str:
    value = value.strip()
    if len(value) < minimum:
        raise _invalid(field, message)
    return value


def _step(item: DataSubjectRequest, kind: str, note: str = "") -> None:
    DataSubjectRequestEvent.objects.create(request=item, kind=kind, note=note, actor_user_id=get_context().actor_id)


def _audit(action: str, item: DataSubjectRequest, *, old: str | None = None, reason: str = "") -> None:
    record(
        action,
        entity_type=item._meta.label,
        entity_id=item.id,
        changes={"status": {"from": old, "to": item.status}} if old != item.status else None,
        reason=reason,
    )


def get_request(request_id: uuid.UUID, *, lock: bool = False) -> DataSubjectRequest:
    qs = DataSubjectRequest.objects.select_for_update() if lock else DataSubjectRequest.objects.all()
    item: DataSubjectRequest | None = qs.filter(id=request_id).first()
    if item is None:
        raise NotFoundError("Pedido não encontrado.", code="privacy_request_not_found")
    return item


def _running(request_id: uuid.UUID) -> DataSubjectRequest:
    item = get_request(request_id, lock=True)
    if item.status not in RUNNING:
        raise ConflictError("Este pedido já foi encerrado.", code="privacy_request_closed")
    return item


def _titular(user_id: uuid.UUID, person_id: uuid.UUID) -> Titular:
    for titular in titulars_for_user(user_id, timezone.localdate()):
        if titular.person_id == person_id:
            return titular
    raise NotFoundError("Titular não encontrado.", code="privacy_subject_not_found")


# ------------------------------------------------------------------ abertura


def _open(kind: str, details: str, **values: object) -> DataSubjectRequest:
    details = details.strip()
    if kind in NEEDS_DETAILS:
        _long_enough("details", details, "Explique o que você precisa.")
    due = timezone.localdate() + timedelta(days=resolve_parameter("privacy.request_days"))
    protocol = "LGPD-" + "".join(secrets.choice(ALPHABET) for _ in range(8))
    try:
        with transaction.atomic():
            item: DataSubjectRequest = DataSubjectRequest.objects.create(
                protocol=protocol, kind=kind, details=details, due_date=due, **values
            )
    except IntegrityError as exc:
        raise ConflictError("Já existe um pedido deste tipo em andamento.", code="privacy_request_running") from exc
    _step(item, Step.OPENED)
    _audit(AuditAction.CREATE, item)
    publish(DataSubjectRequestOpened(aggregate_id=item.id, protocol=protocol, due_date=due))
    return item


@transaction.atomic
def open_from_portal(user_id: uuid.UUID, person_id: uuid.UUID, kind: str, details: str) -> DataSubjectRequest:
    """O titular pede por si; o responsável legal, pelo aluno menor (RN-LGPD-002)."""
    _titular(user_id, person_id)
    return _open(
        kind,
        details,
        subject_person_id=person_id,
        requester_person_id=person_for_user(user_id),
        requester_user_id=user_id,
        channel=DataSubjectRequest.Channel.PORTAL,
    )


@transaction.atomic
def open_in_person(person_id: uuid.UUID, kind: str, details: str) -> DataSubjectRequest:
    """Pedido recebido fora do portal: quem registra diz quem pediu e como a identidade foi conferida."""
    if data_subject(person_id) is None:
        raise _invalid("person_id", "Pessoa não encontrada.")
    _long_enough("details", details, "Informe quem pediu, o que pediu e como a identidade foi conferida.")
    return _open(kind, details, subject_person_id=person_id, channel=DataSubjectRequest.Channel.IN_PERSON)


# ------------------------------------------------------------------ atendimento


def _begin(item: DataSubjectRequest) -> None:
    if item.status == Status.OPEN:
        item.status = Status.IN_PROGRESS
        item.save(update_fields=["status", "updated_at"])
        _step(item, Step.STARTED)
        _audit(AuditAction.UPDATE, item, old=Status.OPEN)


@transaction.atomic
def start(request_id: uuid.UUID) -> DataSubjectRequest:
    item = _running(request_id)
    _begin(item)
    return item


def requester_is_entitled(item: DataSubjectRequest) -> bool:
    """O vínculo pode ter mudado depois do pedido: restrição judicial, fim da guarda, maioridade."""
    if item.requester_user_id is None or item.erased_at is not None:
        return True
    titulars = titulars_for_user(item.requester_user_id, timezone.localdate())
    return any(t.person_id == item.subject_person_id for t in titulars)


def _require_entitled(item: DataSubjectRequest) -> None:
    if not requester_is_entitled(item):
        raise ConflictError(
            "Quem fez o pedido não pode mais receber os dados deste titular. Recuse o pedido e explique o motivo.",
            code="privacy_requester_not_entitled",
        )


def purge_files(item: DataSubjectRequest) -> bool:
    """Elimina os arquivos do pedido, se houver."""
    documents = [d for d in (item.result_document_id, item.data_document_id) if d]
    for document_id in documents:
        purge_document(document_id)
    if documents:
        item.result_document_id = item.data_document_id = None
        item.save(update_fields=["result_document_id", "data_document_id", "updated_at"])
    return bool(documents)


@transaction.atomic
def generate_report(request_id: uuid.UUID) -> DataSubjectRequest:
    """Reúne os dados de todos os módulos. Gerar de novo substitui os arquivos."""
    item = _running(request_id)
    if item.kind not in WITH_REPORT:
        raise ConflictError("Este tipo de pedido não tem relatório.", code="privacy_report_not_applicable")
    _require_entitled(item)
    subject = data_subject(item.subject_person_id)
    if subject is None:
        raise ConflictError("Os dados deste titular já foram eliminados.", code="privacy_subject_erased")
    _begin(item)
    purge_files(item)
    now = timezone.now()
    legal_name, cnpj = tenant_legal(current_tenant_id())
    head = [
        ("Titular", person_names([subject.person_id])[subject.person_id]), ("Protocolo", item.protocol),
        ("Instituição", legal_name), ("CNPJ", cnpj), ("Gerado em", personal_data.text(now)),
    ]  # fmt: skip
    sections = personal_data.collect(subject)
    files = (
        ("result_document_id", "pdf", report.as_pdf(head, sections, f"Protocolo {item.protocol}"), ""),
        ("data_document_id", "json", report.as_json(head, sections, now), "application/json"),
    )
    for field, extension, data, generated_type in files:
        document = create_document(
            owner_type=item._meta.label,
            owner_id=item.id,
            category="privacy_report",
            title=f"Dados do titular {item.protocol}",
            upload=UploadedFile(f"dados-{item.protocol}.{extension}", data),
            data_class=DataClass.SENSITIVE,
            generated_type=generated_type,
        )
        setattr(item, field, document.id)
    item.save(update_fields=["result_document_id", "data_document_id", "updated_at"])
    _step(item, Step.REPORT)
    _audit(AuditAction.EXPORT, item, old=item.status, reason=f"Relatório do titular, {item.protocol}")
    return item


@transaction.atomic
def erase(request_id: uuid.UUID, *, reason: str) -> DataSubjectRequest:
    """Aprova e executa a eliminação em todos os módulos, na mesma transação (RN-LGPD-004)."""
    reason = _long_enough("reason", reason, "Explique a decisão.")
    item = _running(request_id)
    if item.kind != Kind.ERASURE:
        raise ConflictError("Este pedido não é de eliminação.", code="privacy_erasure_not_applicable")
    if item.erased_at is not None:
        raise ConflictError("Os dados já foram eliminados.", code="privacy_subject_erased")
    _require_entitled(item)
    _begin(item)
    subject = data_subject(item.subject_person_id)
    summary = personal_data.Erased()
    if subject is not None:  # nulo: já anonimizado pelo cadastro
        summary = personal_data.erase(subject, reason=f"{item.protocol}: {reason}")
    item.refresh_from_db()
    item.erased_at = timezone.now()
    item.erasure_summary = asdict(summary)
    item.save(update_fields=["erased_at", "erasure_summary", "updated_at"])
    _step(item, Step.ERASED, reason)
    _audit(AuditAction.DELETE, item, old=item.status, reason=reason)
    # Quem pediu a eliminação dos próprios dados ainda precisa entrar para ler a resposta (close_expired).
    if subject is not None and subject.user_id and subject.user_id != item.requester_user_id:
        _end_access(item, subject.user_id)
    return item


def _end_access(item: DataSubjectRequest, user_id: uuid.UUID) -> bool:
    if person_for_user(user_id) is not None or not end_portal_access(user_id):
        return False
    _step(item, Step.ACCESS_ENDED)
    return True


def _close(item: DataSubjectRequest, status: str, step: str, resolution: str, actor_id: uuid.UUID) -> None:
    old, item.status = item.status, status
    item.resolution = resolution
    item.closed_at = timezone.now()
    item.closed_by = actor_id
    if item.result_document_id or item.erased_at:
        item.result_expires_at = item.closed_at + timedelta(days=resolve_parameter("privacy.report_days"))
    item.save()
    _step(item, step)
    _audit(AuditAction.UPDATE, item, old=old)
    if item.requester_user_id:
        publish(
            DataSubjectRequestClosed(
                aggregate_id=item.id, protocol=item.protocol, requester_user_id=item.requester_user_id
            )
        )


@transaction.atomic
def answer(request_id: uuid.UUID, *, resolution: str, actor_id: uuid.UUID) -> DataSubjectRequest:
    resolution = _long_enough("resolution", resolution, "Escreva a resposta ao titular.")
    item = _running(request_id)
    if item.kind in WITH_REPORT and item.result_document_id is None:
        raise ConflictError("Gere o relatório antes de responder.", code="privacy_report_required")
    if item.kind == Kind.ERASURE and item.erased_at is None:
        raise ConflictError("Elimine os dados antes de responder, ou recuse o pedido.", code="privacy_erasure_required")
    if item.kind != Kind.ERASURE:
        _require_entitled(item)
    _close(item, Status.ANSWERED, Step.ANSWERED, resolution, actor_id)
    return item


@transaction.atomic
def reject(request_id: uuid.UUID, *, resolution: str, actor_id: uuid.UUID) -> DataSubjectRequest:
    resolution = _long_enough("resolution", resolution, "Explique ao titular por que o pedido foi recusado.")
    item = _running(request_id)
    if item.erased_at is not None:
        raise ConflictError("Os dados já foram eliminados: responda ao pedido.", code="privacy_subject_erased")
    purge_files(item)
    _close(item, Status.REJECTED, Step.REJECTED, resolution, actor_id)
    return item


# ------------------------------------------------------------------ entrega


def _file(item: DataSubjectRequest, extension: str) -> Download:
    document_id = item.result_document_id if extension == "pdf" else item.data_document_id
    if document_id is None:
        raise NotFoundError("Arquivo não encontrado.", code="privacy_file_not_found")
    _audit(AuditAction.EXPORT, item, old=item.status, reason=f"Download {extension}, {item.protocol}")
    return download_url(document_id, reason=item.protocol)


@transaction.atomic
def staff_download(request_id: uuid.UUID, extension: str) -> Download:
    return _file(get_request(request_id), extension)


def own_request(user_id: uuid.UUID, request_id: uuid.UUID) -> DataSubjectRequest:
    item = DataSubjectRequest.objects.filter(id=request_id, requester_user_id=user_id).first()
    if item is None:
        raise NotFoundError("Pedido não encontrado.", code="privacy_request_not_found")
    return item


def is_downloadable(item: DataSubjectRequest) -> bool:
    """Respondido, dentro do prazo e com o vínculo ainda válido."""
    return (
        item.status == Status.ANSWERED
        and item.result_document_id is not None
        and item.result_expires_at is not None
        and item.result_expires_at > timezone.now()
        and requester_is_entitled(item)
    )


@transaction.atomic
def portal_download(user_id: uuid.UUID, request_id: uuid.UUID, extension: str) -> Download:
    item = own_request(user_id, request_id)
    if not is_downloadable(item):
        raise NotFoundError("O arquivo não está mais disponível.", code="privacy_file_not_found")
    return _file(item, extension)


def close_expired() -> int:
    """Elimina os arquivos vencidos e encerra o acesso de quem pediu a eliminação e já pôde ler a resposta."""
    count = 0
    expired = DataSubjectRequest.objects.filter(result_expires_at__lte=timezone.now())
    for request_id in expired.values_list("id", flat=True):
        with transaction.atomic():
            item = get_request(request_id, lock=True)
            changed = purge_files(item)
            if changed:
                _step(item, Step.FILES_PURGED)
            user_id = item.requester_user_id
            own = item.erased_at and item.requester_person_id == item.subject_person_id
            if own and user_id and _end_access(item, user_id):
                item.requester_user_id = None
                item.save(update_fields=["requester_user_id", "updated_at"])
                changed = True
            count += changed
    return count


# ------------------------------------------------------------------ consentimentos


@transaction.atomic
def publish_term(purpose: str, body: str, *, actor_id: uuid.UUID) -> ConsentTerm:
    """Texto novo para uma finalidade existente cria a próxima versão e aposenta a anterior."""
    purpose = " ".join(purpose.split())
    if not purpose:
        raise _invalid("purpose", "Informe a finalidade.")
    body = _long_enough("body", body, "Escreva o texto do termo.", MIN_TERM)
    versions = list(ConsentTerm.objects.select_for_update().filter(purpose__iexact=purpose).order_by("-version"))
    if versions and versions[0].is_active and versions[0].body == body:
        raise _invalid("body", "O texto é igual ao da versão em vigor.")
    now = timezone.now()
    ConsentTerm.objects.filter(purpose__iexact=purpose, is_active=True).update(is_active=False, updated_at=now)
    term: ConsentTerm = ConsentTerm.objects.create(
        purpose=versions[0].purpose if versions else purpose,
        version=versions[0].version + 1 if versions else 1,
        body=body,
        published_at=now,
        published_by=actor_id,
    )
    record(
        AuditAction.CREATE,
        entity_type=term._meta.label,
        entity_id=term.id,
        changes={"purpose": {"from": None, "to": term.purpose}, "version": {"from": None, "to": term.version}},
    )
    return term


def get_term(term_id: uuid.UUID) -> ConsentTerm:
    term: ConsentTerm | None = ConsentTerm.objects.filter(id=term_id).first()
    if term is None:
        raise NotFoundError("Termo não encontrado.", code="consent_term_not_found")
    return term


@transaction.atomic
def retire_term(term_id: uuid.UUID) -> ConsentTerm:
    """Deixa de oferecer o termo. Os consentimentos dados continuam valendo até a revogação."""
    term = get_term(term_id)
    if not term.is_active:
        raise ConflictError("Este termo já saiu de uso.", code="consent_term_inactive")
    term.is_active = False
    term.save(update_fields=["is_active", "updated_at"])
    record(
        AuditAction.UPDATE,
        entity_type=term._meta.label,
        entity_id=term.id,
        changes={"is_active": {"from": True, "to": False}},
    )
    return term


@transaction.atomic
def grant_consent(user_id: uuid.UUID, term_id: uuid.UUID, person_id: uuid.UUID) -> Consent:
    """Aceite do titular ou do responsável legal, com a prova de qual texto foi aceito (RN-LGPD-003)."""
    _titular(user_id, person_id)
    granted_by = person_for_user(user_id) or person_id
    term = ConsentTerm.objects.select_for_update().filter(id=term_id, is_active=True).first()
    if term is None:
        raise ConflictError("O texto do termo mudou. Leia a versão atual.", code="consent_term_inactive")
    current: Consent | None = term.consents.filter(subject_person_id=person_id, revoked_at__isnull=True).first()
    if current is not None:
        return current
    ctx = get_context()
    consent: Consent = Consent.objects.create(
        term=term,
        subject_person_id=person_id,
        granted_by_person_id=granted_by,
        granted_at=timezone.now(),
        evidence={
            "channel": "portal",
            "ip": ctx.ip_address,
            "user_agent": ctx.user_agent,
            "text_sha256": hashlib.sha256(term.body.encode()).hexdigest(),
        },
    )
    record(AuditAction.CREATE, entity_type=consent._meta.label, entity_id=consent.id)
    return consent


def _revoke(consent: Consent, reason: str) -> None:
    """Revoga a finalidade inteira: aceites de versões anteriores também deixam de valer."""
    now = timezone.now()
    active = Consent.objects.filter(
        term__purpose=consent.term.purpose, subject_person_id=consent.subject_person_id, revoked_at__isnull=True
    )
    for item in active.select_for_update():
        item.revoked_at, item.revoke_reason = now, reason
        item.revoked_by_user_id = get_context().actor_id
        item.save(update_fields=["revoked_at", "revoke_reason", "revoked_by_user_id", "updated_at"])
        record(
            AuditAction.UPDATE,
            entity_type=item._meta.label,
            entity_id=item.id,
            changes={"revoked_at": {"from": None, "to": now.isoformat()}},
            reason=reason,
        )


def _consent(consent_id: uuid.UUID) -> Consent:
    consent: Consent | None = Consent.objects.select_related("term").filter(id=consent_id).first()
    if consent is None:
        raise NotFoundError("Consentimento não encontrado.", code="consent_not_found")
    return consent


@transaction.atomic
def revoke_from_portal(user_id: uuid.UUID, consent_id: uuid.UUID) -> None:
    """A qualquer tempo, por qualquer responsável legal do menor ou pelo próprio titular (RN-LGPD-003)."""
    consent = _consent(consent_id)
    if all(t.person_id != consent.subject_person_id for t in titulars_for_user(user_id, timezone.localdate())):
        raise NotFoundError("Consentimento não encontrado.", code="consent_not_found")
    _revoke(consent, "")


@transaction.atomic
def revoke_by_school(consent_id: uuid.UUID, *, reason: str) -> None:
    """Revogação pedida fora do portal, por exemplo por quem já não tem acesso."""
    _revoke(_consent(consent_id), _long_enough("reason", reason, "Informe quem pediu a revogação e como."))
