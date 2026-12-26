"""Meus dados no portal: o que a família altera direto e o que depende da Secretaria (RF-POR-006, HU-POR-003).

Contatos, endereço e contatos de emergência mudam na hora, com auditoria. Os campos críticos viram um
pedido, que a Secretaria aprova ou recusa. Quem altera: a própria pessoa e o responsável legal do aluno
menor (``titulars_for_user``); fora disso, 404.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any, ClassVar

from django.db import transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.documents.interfaces import UploadedFile
from apps.people import services
from apps.people.interfaces import Titular, person_for_user, person_user_id, titulars_for_user
from apps.people.models import CRITICAL_FIELDS, Address, Person, PersonChangeRequest, PersonContact, PersonDocument
from apps.people.services import _audit, _clean_person, _get_person, _invalid, _snapshot, vars_of

Status = PersonChangeRequest.Status

#: Comprovantes aceitos com o pedido. Laudo e decisão judicial são entregues à escola.
PROOF_KINDS = (
    PersonDocument.Kind.RG,
    PersonDocument.Kind.CPF,
    PersonDocument.Kind.BIRTH_CERTIFICATE,
    PersonDocument.Kind.OTHER,
)
PHONE_KINDS = (PersonContact.Kind.MOBILE, PersonContact.Kind.WHATSAPP, PersonContact.Kind.PHONE)
REQUEST_FIELDS = ("person_id", "field_names", "status", "rejection_reason")
MIN_REASON = 10


@dataclass(frozen=True, kw_only=True)
class PersonChangeReviewed(DomainEvent):
    """A Secretaria decidiu; quem pediu é avisado, sem o conteúdo da alteração."""

    event_type: ClassVar[str] = "PersonChangeReviewed"
    aggregate_type: ClassVar[str] = "people.PersonChangeRequest"
    requester_user_id: uuid.UUID
    approved: bool


def titular(user_id: uuid.UUID, person_id: uuid.UUID) -> Titular:
    found = next((t for t in titulars_for_user(user_id, timezone.localdate()) if t.person_id == person_id), None)
    if found is None:
        raise NotFoundError("Pessoa não encontrada.", code="person_not_found")
    return found


# ------------------------------------------------------------------ alteração direta


def portal_contacts(person: Person) -> list[dict[str, Any]]:
    """Contatos da pessoa. O e-mail que só existe na ficha entra na lista, para não parecer que falta."""
    rows = [
        {"kind": c.kind, "value": c.value, "is_primary": c.is_primary}
        for c in person.contacts.order_by("-is_primary", "created_at")
    ]
    if person.email and not any(r["kind"] == PersonContact.Kind.EMAIL for r in rows):
        rows.append({"kind": PersonContact.Kind.EMAIL.value, "value": person.email, "is_primary": True})
    return rows


@transaction.atomic
def save_contacts(user_id: uuid.UUID, person_id: uuid.UUID, contacts: list[services.ContactInput]) -> None:
    who = titular(user_id, person_id)
    if who.is_self and not any(c.kind in PHONE_KINDS for c in contacts):
        raise _invalid("contacts", "Deixe ao menos um telefone, para a escola falar com você.", code="phone_required")
    services.set_contacts(person_id, contacts)
    emails = sorted((c for c in contacts if c.kind == PersonContact.Kind.EMAIL), key=lambda c: not c.is_primary)
    email = emails[0].value.strip() if emails else ""
    person = _get_person(person_id, lock=True)
    if person.email != email:
        before = _snapshot(person, ("email",))
        person.email = email
        person.save(update_fields=["email", "updated_at"])
        _audit(AuditAction.UPDATE, person, before, _snapshot(person, ("email",)))


def main_address(person: Person) -> Address | None:
    home: Address | None = person.addresses.order_by("-is_primary", "created_at").first()
    return home


@transaction.atomic
def save_address(
    user_id: uuid.UUID, person_id: uuid.UUID, data: services.AddressInput, *, also_for: Iterable[uuid.UUID] = ()
) -> None:
    """Troca o endereço principal. ``also_for`` repete a troca para outros de quem a pessoa cuida."""
    # Ordem fixa: dois responsáveis salvando ao mesmo tempo não se bloqueiam.
    for target in sorted({person_id, *also_for}):
        titular(user_id, target)
        person = _get_person(target, lock=True)
        home = main_address(person)
        values = {**vars_of(data), "is_primary": True}
        if home is not None:
            values |= {"kind": home.kind, "zone": home.zone}
        rest = person.addresses.order_by("created_at")
        others = [
            services.AddressInput(**{**_snapshot(a, services.ADDRESS_FIELDS), "is_primary": False})
            for a in (rest.exclude(id=home.id) if home else rest)
        ]
        services.set_addresses(target, [services.AddressInput(**values), *others])


def save_emergency_contacts(
    user_id: uuid.UUID, person_id: uuid.UUID, contacts: list[services.EmergencyContactInput]
) -> None:
    titular(user_id, person_id)
    services.set_emergency_contacts(person_id, contacts)


# ------------------------------------------------------------------ pedido de alteração


def _encode(values: dict[str, Any]) -> dict[str, Any]:
    return {k: v.isoformat() if isinstance(v, date) else v for k, v in values.items()}


def requested_values(item: PersonChangeRequest) -> dict[str, Any]:
    values = dict(item.changes)
    if values.get("birth_date"):
        values["birth_date"] = date.fromisoformat(values["birth_date"])
    return values


@transaction.atomic
def request_change(
    user_id: uuid.UUID, person_id: uuid.UUID, wanted: dict[str, Any], *,
    proof_kind: str = "", proof: UploadedFile | None = None,
) -> PersonChangeRequest:  # fmt: skip
    """Guarda só o que muda. CPF de outra pessoa não é apontado aqui: diria quem já está no cadastro."""
    titular(user_id, person_id)
    requester_id = person_for_user(user_id)
    assert requester_id is not None  # noqa: S101 (``titular`` só acha quem tem pessoa vinculada)
    person = _get_person(person_id, lock=True)
    if person.change_requests.filter(status=Status.PENDING).exists():
        raise ConflictError(
            "Já há uma alteração aguardando a Secretaria. Cancele-a para pedir outra.", code="change_request_pending"
        )
    current = _snapshot(person, services.PERSON_FIELDS)
    asked = {name: value for name, value in wanted.items() if name in CRITICAL_FIELDS}
    clean = _clean_person(services.PersonInput(**{**current, **asked}))
    changes = {name: clean[name] for name in asked if clean[name] != current[name]}
    if not changes:
        raise DomainError("Nenhum dado foi alterado.", code="nothing_changed")
    document = None
    if proof is not None:
        if proof_kind not in PROOF_KINDS:
            raise _invalid("proof_kind", "Escolha o tipo do comprovante.")
        document = services.add_person_document(person_id, services.PersonDocumentInput(kind=proof_kind), proof)
    item: PersonChangeRequest = PersonChangeRequest.objects.create(
        person=person,
        requester_id=requester_id,
        field_names=[name for name in CRITICAL_FIELDS if name in changes],
        changes=_encode(changes),
        document=document,
    )
    _audit(AuditAction.CREATE, item, None, _snapshot(item, REQUEST_FIELDS))
    return item


def get_change_request(request_id: uuid.UUID, *, lock: bool = False) -> PersonChangeRequest:
    qs = PersonChangeRequest.objects.filter(id=request_id, person__anonymized_at__isnull=True)
    if lock:
        qs = qs.select_for_update()
    item: PersonChangeRequest | None = qs.first()
    if item is None:
        raise NotFoundError("Pedido de alteração não encontrado.", code="change_request_not_found")
    return item


def _pending(request_id: uuid.UUID) -> PersonChangeRequest:
    item = get_change_request(request_id, lock=True)
    if item.status != Status.PENDING:
        raise ConflictError("Este pedido já foi decidido ou cancelado.", code="change_request_closed")
    return item


def _close(item: PersonChangeRequest, status: str, actor_id: uuid.UUID, reason: str = "") -> None:
    before = _snapshot(item, REQUEST_FIELDS)
    item.status = status
    item.changes = {}
    item.decided_by = actor_id
    item.decided_at = timezone.now()
    item.rejection_reason = reason
    item.save()
    _audit(AuditAction.UPDATE, item, before, _snapshot(item, REQUEST_FIELDS))


def _notify_requester(item: PersonChangeRequest) -> None:
    user_id = person_user_id(item.requester_id)
    if user_id is not None:
        publish(
            PersonChangeReviewed(
                aggregate_id=item.id, requester_user_id=user_id, approved=item.status == Status.APPROVED
            )
        )


@transaction.atomic
def cancel_change(user_id: uuid.UUID, request_id: uuid.UUID) -> None:
    """Desiste do pedido; o comprovante enviado com ele também sai."""
    item = get_change_request(request_id, lock=True)
    titular(user_id, item.person_id)
    item = _pending(request_id)
    document_id = item.document_id
    _close(item, Status.CANCELLED, user_id)
    if document_id is not None:
        services.remove_person_document(document_id, actor_id=user_id)


@transaction.atomic
def approve_change(request_id: uuid.UUID, *, actor_id: uuid.UUID) -> PersonChangeRequest:
    """Aplica os valores pedidos sobre a ficha atual, pelas regras do cadastro (CPF único, maioridade)."""
    item = _pending(request_id)
    current = _snapshot(_get_person(item.person_id, lock=True), services.PERSON_FIELDS)
    services.update_person(item.person_id, services.PersonInput(**{**current, **requested_values(item)}))
    _close(item, Status.APPROVED, actor_id)
    _notify_requester(item)
    return item


@transaction.atomic
def reject_change(request_id: uuid.UUID, *, reason: str, actor_id: uuid.UUID) -> PersonChangeRequest:
    reason = " ".join(reason.split())
    if len(reason) < MIN_REASON:
        raise _invalid("reason", "Explique o motivo a quem pediu (mínimo de 10 caracteres).")
    item = _pending(request_id)
    _close(item, Status.REJECTED, actor_id, reason)
    _notify_requester(item)
    return item


def requester_is_entitled(item: PersonChangeRequest) -> bool:
    """Quem pediu ainda responde pela pessoa? A guarda pode ter mudado depois do pedido."""
    user_id = person_user_id(item.requester_id)
    return user_id is not None and any(
        t.person_id == item.person_id for t in titulars_for_user(user_id, timezone.localdate())
    )
