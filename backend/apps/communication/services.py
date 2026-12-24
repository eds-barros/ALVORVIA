"""Comunicados, entrega por e-mail, modelos de mensagem e preferências (RF-COM-001 a 003).

Público de um comunicado (proposta A VALIDAR):
- membros ativos do tenant com atribuição vigente de algum dos perfis escolhidos (vazio = todos),
  em alguma das unidades escolhidas (vazio = todas; atribuição sem unidade alcança qualquer uma);
- com turmas escolhidas, o público fica restrito aos professores com alocação vigente nelas.
  Alunos e responsáveis entram quando houver matrícula e acesso ao portal (C3.2 e C4).
"""

from __future__ import annotations

import string
import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from django.db import connection, transaction
from django.db.models import Model
from django.utils import timezone
from django_tenants.utils import get_tenant_model

from apps.access.interfaces import users_with_roles
from apps.audit.interfaces import AuditAction, compute_changes, record
from apps.communication.models import (
    Announcement,
    AnnouncementRecipient,
    Category,
    Channel,
    EmailDelivery,
    MessageTemplate,
    NotificationPreference,
    PushDelivery,
    PushSubscription,
)
from apps.core.exceptions import DomainError, NotFoundError
from apps.curriculum.interfaces import class_group_teacher_ids, class_group_units
from apps.identity.interfaces import active_member_contacts
from apps.people.interfaces import teacher_user_ids

ANNOUNCEMENT_TEMPLATE = "announcement.published"
DEFAULT_SUBJECT = "Novo comunicado: ${title}"
DEFAULT_BODY = "Olá, ${name}.\n\n${title}\n\n${body}\n\nAcesse o ALVORVIA para ler o comunicado completo."
MAX_TARGETS = 50
MAX_RECIPIENTS = 20_000
_PUBLISH_FIELDS = ("status", "published_at", "recipients_total")
_FIELDS = ("title", "body", "unit_ids", "role_codes", "class_group_ids", "requires_ack", "send_email", "expires_on")


def _invalid(field_name: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field_name: [message]})


def _audit(action: str, obj: Model, before: Any, after: Any, unit_id: uuid.UUID | None = None) -> None:
    record(
        action,
        entity_type=obj._meta.label,
        entity_id=obj.pk,
        unit_id=unit_id,
        changes=compute_changes(type(obj), before, after),
    )


def _snapshot(obj: Model, fields: tuple[str, ...]) -> dict[str, Any]:
    return {name: getattr(obj, name) for name in fields}


def render(text: str, context: dict[str, Any]) -> str:
    """Substitui ``${nome}``; variáveis desconhecidas ficam como estão."""
    return string.Template(text).safe_substitute({k: str(v) for k, v in context.items()})


# ------------------------------------------------------------------ comunicados


@dataclass
class AnnouncementInput:
    title: str
    body: str
    unit_ids: list[uuid.UUID] = field(default_factory=list)
    role_codes: list[str] = field(default_factory=list)
    class_group_ids: list[uuid.UUID] = field(default_factory=list)
    requires_ack: bool = False
    send_email: bool = True
    expires_on: date | None = None


def _validate(data: AnnouncementInput) -> None:
    if not data.title.strip():
        raise _invalid("title", "Informe o título.")
    if not data.body.strip():
        raise _invalid("body", "Informe o texto do comunicado.")
    for name in ("unit_ids", "role_codes", "class_group_ids"):
        if len(getattr(data, name)) > MAX_TARGETS:
            raise _invalid(name, f"Escolha no máximo {MAX_TARGETS} itens.")
    if "support" in data.role_codes:
        raise _invalid("role_codes", "Perfil inválido para comunicados.")
    if data.expires_on is not None and data.expires_on < timezone.localdate():
        raise _invalid("expires_on", "A validade não pode estar no passado.")
    if data.class_group_ids:
        units = class_group_units(data.class_group_ids)
        if len(units) != len(set(data.class_group_ids)):
            raise _invalid("class_group_ids", "Turma não encontrada.")
        if data.unit_ids and not set(units.values()) <= set(data.unit_ids):
            raise _invalid("class_group_ids", "A turma é de unidade fora do público escolhido.")


def target_units(data: AnnouncementInput | Announcement) -> list[uuid.UUID]:
    """Unidades alcançadas (para o escopo de quem publica): as escolhidas ou as das turmas."""
    if data.unit_ids:
        return list(data.unit_ids)
    if data.class_group_ids:
        return sorted(set(class_group_units(list(data.class_group_ids)).values()))
    return []


@transaction.atomic
def create_announcement(data: AnnouncementInput, *, actor_id: uuid.UUID) -> Announcement:
    """Cria o comunicado como rascunho."""
    _validate(data)
    values = {name: getattr(data, name) for name in _FIELDS}
    values["title"] = data.title.strip()
    values["unit_ids"] = target_units(data)
    announcement = Announcement.objects.create(**values, created_by=actor_id, updated_by=actor_id)
    _audit(AuditAction.CREATE, announcement, None, _snapshot(announcement, _FIELDS))
    return announcement


def _get(announcement_id: uuid.UUID, *, lock: bool = False) -> Announcement:
    qs = Announcement.objects.select_for_update() if lock else Announcement.objects.all()
    announcement: Announcement | None = qs.filter(id=announcement_id).first()
    if announcement is None:
        raise NotFoundError("Comunicado não encontrado.", code="announcement_not_found")
    return announcement


@transaction.atomic
def update_announcement(announcement_id: uuid.UUID, data: AnnouncementInput, *, actor_id: uuid.UUID) -> Announcement:
    """Altera um rascunho. Publicado não muda: arquive e publique outro."""
    announcement = _get(announcement_id, lock=True)
    if announcement.status != Announcement.Status.DRAFT:
        raise DomainError("Só é possível alterar rascunhos.", code="announcement_not_draft")
    _validate(data)
    before = _snapshot(announcement, _FIELDS)
    for name in _FIELDS:
        setattr(announcement, name, getattr(data, name))
    announcement.title = data.title.strip()
    announcement.unit_ids = target_units(data)
    announcement.updated_by = actor_id
    announcement.save()
    _audit(AuditAction.UPDATE, announcement, before, _snapshot(announcement, _FIELDS))
    return announcement


@transaction.atomic
def delete_announcement(announcement_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    """Exclui um rascunho (publicados são arquivados, para manter as confirmações)."""
    announcement = _get(announcement_id, lock=True)
    if announcement.status != Announcement.Status.DRAFT:
        raise DomainError("Comunicado publicado não pode ser excluído; arquive-o.", code="announcement_not_draft")
    _audit(AuditAction.DELETE, announcement, _snapshot(announcement, _FIELDS), None)
    announcement.delete()


def resolve_audience(announcement: Announcement | AnnouncementInput, tenant_id: uuid.UUID, on: date) -> set[uuid.UUID]:
    """Usuários que recebem o comunicado (membros ativos do tenant)."""
    users = users_with_roles(list(announcement.role_codes), target_units(announcement), on)
    if announcement.class_group_ids:
        users &= teacher_user_ids(class_group_teacher_ids(list(announcement.class_group_ids), on))
    return set(active_member_contacts(tenant_id, sorted(users)))


def current_tenant_id() -> uuid.UUID:
    """Tenant do schema corrente (``schema_context`` usa um tenant sem ``id``: busca pelo schema)."""
    tenant = connection.tenant  # type: ignore[attr-defined]
    tenant_id = getattr(tenant, "id", None)
    if tenant_id is None:
        tenant_id = get_tenant_model().objects.values_list("id", flat=True).get(schema_name=connection.schema_name)  # type: ignore[attr-defined]
    return uuid.UUID(str(tenant_id))


@transaction.atomic
def publish_announcement(announcement_id: uuid.UUID, *, actor_id: uuid.UUID) -> Announcement:
    """Resolve o público, grava os destinatários e enfileira os e-mails (RF-COM-001/002)."""
    announcement = _get(announcement_id, lock=True)
    if announcement.status != Announcement.Status.DRAFT:
        raise DomainError("O comunicado já foi publicado.", code="announcement_not_draft")
    tenant_id = current_tenant_id()
    now = timezone.now()
    audience = resolve_audience(announcement, tenant_id, timezone.localdate())
    if not audience:
        raise DomainError("Nenhum destinatário corresponde ao público escolhido.", code="audience_empty")
    if len(audience) > MAX_RECIPIENTS:
        raise DomainError("Público acima do limite por comunicado.", code="audience_too_large")
    AnnouncementRecipient.objects.bulk_create(
        AnnouncementRecipient(announcement=announcement, user_id=user_id) for user_id in sorted(audience)
    )
    before = _snapshot(announcement, _PUBLISH_FIELDS)
    announcement.status = Announcement.Status.PUBLISHED
    announcement.published_at = now
    announcement.published_by = actor_id
    announcement.recipients_total = len(audience)
    announcement.updated_by = actor_id
    announcement.save()
    _audit(
        AuditAction.UPDATE,
        announcement,
        before,
        _snapshot(announcement, ("status", "published_at", "recipients_total")),
    )
    queued = _queue_emails(announcement, tenant_id, audience) if announcement.send_email else 0
    queued += _queue_push(announcement, audience)
    if queued:
        from apps.communication.tasks import send_pending_emails

        transaction.on_commit(send_pending_emails.delay)
    return announcement


PUSH_BODY_LIMIT = 140


def _queue_push(announcement: Announcement, audience: set[uuid.UUID]) -> int:
    """Push para quem tem navegador inscrito e não desligou o canal (RF-COM-002, C3.2)."""
    subscribed = set(PushSubscription.objects.filter(user_id__in=audience).values_list("user_id", flat=True))
    targets = subscribed - disabled_users(Category.ANNOUNCEMENT, Channel.PUSH, subscribed)
    body = " ".join(announcement.body.split())
    if len(body) > PUSH_BODY_LIMIT:
        body = body[: PUSH_BODY_LIMIT - 1].rstrip() + "…"
    rows = [
        PushDelivery(
            user_id=user_id,
            category=Category.ANNOUNCEMENT,
            source_type=Announcement._meta.label,
            source_id=announcement.id,
            title=announcement.title[:120],
            body=body,
            url="/portal/avisos",
        )
        for user_id in sorted(targets)
    ]
    PushDelivery.objects.bulk_create(rows)
    return len(rows)


def _queue_emails(announcement: Announcement, tenant_id: uuid.UUID, audience: set[uuid.UUID]) -> int:
    muted = disabled_users(Category.ANNOUNCEMENT, Channel.EMAIL, audience)
    contacts = active_member_contacts(tenant_id, sorted(audience - muted))
    template = MessageTemplate.objects.filter(code=ANNOUNCEMENT_TEMPLATE, is_active=True).first()
    subject_tpl = template.subject if template and template.subject else DEFAULT_SUBJECT
    body_tpl = template.body if template else DEFAULT_BODY
    rows = []
    for contact in contacts.values():
        context = {"name": contact.display_name, "title": announcement.title, "body": announcement.body}
        rows.append(
            EmailDelivery(
                user_id=contact.user_id,
                category=Category.ANNOUNCEMENT,
                source_type=Announcement._meta.label,
                source_id=announcement.id,
                subject=render(subject_tpl, context)[:200],
                body=render(body_tpl, context),
            )
        )
    EmailDelivery.objects.bulk_create(rows)
    return len(rows)


@transaction.atomic
def archive_announcement(announcement_id: uuid.UUID, *, actor_id: uuid.UUID) -> Announcement:
    """Retira o comunicado das caixas de entrada; leituras e confirmações são mantidas."""
    announcement = _get(announcement_id, lock=True)
    if announcement.status != Announcement.Status.PUBLISHED:
        raise DomainError("Só comunicados publicados podem ser arquivados.", code="announcement_not_published")
    announcement.status = Announcement.Status.ARCHIVED
    announcement.updated_by = actor_id
    announcement.save()
    _audit(AuditAction.UPDATE, announcement, {"status": "published"}, {"status": "archived"})
    return announcement


# ------------------------------------------------------------------ caixa de entrada


def inbox(user_id: uuid.UUID) -> Any:
    """Comunicados publicados e vigentes do usuário, do mais recente ao mais antigo."""
    today = timezone.localdate()
    return (
        AnnouncementRecipient.objects.select_related("announcement")
        .filter(user_id=user_id, announcement__status=Announcement.Status.PUBLISHED)
        .exclude(announcement__expires_on__lt=today)
        .order_by("-announcement__published_at")
    )


def _recipient(announcement_id: uuid.UUID, user_id: uuid.UUID) -> AnnouncementRecipient:
    row: AnnouncementRecipient | None = (
        inbox(user_id).select_for_update(of=("self",)).filter(announcement_id=announcement_id).first()
    )
    if row is None:
        raise NotFoundError("Comunicado não encontrado.", code="announcement_not_found")
    return row


@transaction.atomic
def mark_read(announcement_id: uuid.UUID, user_id: uuid.UUID) -> AnnouncementRecipient:
    """Registra a primeira leitura (idempotente)."""
    row = _recipient(announcement_id, user_id)
    if row.read_at is None:
        row.read_at = timezone.now()
        row.save(update_fields=["read_at"])
    return row


@transaction.atomic
def acknowledge(announcement_id: uuid.UUID, user_id: uuid.UUID) -> AnnouncementRecipient:
    """Confirma a leitura de comunicado que a exige (idempotente; também marca como lido)."""
    row = _recipient(announcement_id, user_id)
    if not row.announcement.requires_ack:
        raise DomainError("Este comunicado não pede confirmação de leitura.", code="ack_not_required")
    now = timezone.now()
    if row.acknowledged_at is None:
        row.acknowledged_at = now
        row.read_at = row.read_at or now
        row.save(update_fields=["acknowledged_at", "read_at"])
        record(
            AuditAction.UPDATE,
            entity_type=AnnouncementRecipient._meta.label,
            entity_id=row.announcement_id,
            changes={"acknowledged_at": {"from": None, "to": now.isoformat()}},
        )
    return row


# ------------------------------------------------------------------ preferências


def disabled_users(category: str, channel: str, user_ids: set[uuid.UUID]) -> set[uuid.UUID]:
    """Usuários que desativaram o canal para a categoria."""
    return set(
        NotificationPreference.objects.filter(
            user_id__in=user_ids, category=category, channel=channel, enabled=False
        ).values_list("user_id", flat=True)
    )


def preferences(user_id: uuid.UUID) -> list[dict[str, Any]]:
    """Todas as combinações de categoria e canal com o estado do usuário (padrão: ativo)."""
    stored = {(p.category, p.channel): p.enabled for p in NotificationPreference.objects.filter(user_id=user_id)}
    return [
        {"category": cat, "channel": ch, "enabled": stored.get((cat, ch), True)}
        for cat in Category.values
        for ch in Channel.values
    ]


@transaction.atomic
def set_preference(user_id: uuid.UUID, category: str, channel: str, *, enabled: bool) -> None:
    """Ativa ou desativa um canal para uma categoria (RF-COM-003)."""
    if category not in Category.values:
        raise _invalid("category", "Categoria inválida.")
    if channel not in Channel.values:
        raise _invalid("channel", "Canal inválido.")
    NotificationPreference.objects.update_or_create(
        user_id=user_id, category=category, channel=channel, defaults={"enabled": enabled}
    )


# ------------------------------------------------------------------ avisos automáticos


@dataclass(frozen=True)
class Notice:
    """Aviso gerado pelo sistema. ``push_body`` aparece na tela bloqueada: sem dados do aluno."""

    category: str
    source_type: str
    source_id: uuid.UUID
    title: str
    body: str
    push_body: str
    url: str


def notify(user_ids: set[uuid.UUID], notice: Notice) -> int:
    """Enfileira e-mail e push aos membros ativos, conforme as preferências. Retorna quantos envios."""
    contacts = active_member_contacts(current_tenant_id(), sorted(user_ids))
    users = set(contacts)
    source = {"category": notice.category, "source_type": notice.source_type, "source_id": notice.source_id}
    by_email = users - disabled_users(notice.category, Channel.EMAIL, users)
    EmailDelivery.objects.bulk_create(
        EmailDelivery(
            user_id=user_id,
            subject=notice.title[:200],
            body=f"Olá, {contacts[user_id].display_name}.\n\n{notice.body}",
            **source,
        )
        for user_id in sorted(by_email)
    )
    subscribed = set(PushSubscription.objects.filter(user_id__in=users).values_list("user_id", flat=True))
    by_push = subscribed - disabled_users(notice.category, Channel.PUSH, subscribed)
    PushDelivery.objects.bulk_create(
        PushDelivery(
            user_id=user_id, title=notice.title[:120], body=notice.push_body[:240], url=notice.url, **source
        )
        for user_id in sorted(by_push)
    )  # fmt: skip
    queued = len(by_email) + len(by_push)
    if queued:
        from apps.communication.tasks import send_pending_emails

        transaction.on_commit(send_pending_emails.delay)
    return queued


# ------------------------------------------------------------------ modelos de mensagem


@dataclass
class TemplateInput:
    code: str
    name: str
    channel: str
    subject: str
    body: str
    is_active: bool = True


_TEMPLATE_FIELDS = ("code", "name", "channel", "subject", "body", "is_active")


def _validate_template(data: TemplateInput, exclude_id: uuid.UUID | None = None) -> None:
    if not data.name.strip():
        raise _invalid("name", "Informe o nome.")
    if not data.body.strip():
        raise _invalid("body", "Informe o corpo da mensagem.")
    if data.channel == Channel.EMAIL and not data.subject.strip():
        raise _invalid("subject", "Informe o assunto do e-mail.")
    try:
        string.Template(data.subject + data.body).substitute({})
    except KeyError:
        pass
    except ValueError:
        raise _invalid("body", "Variável mal formada; use ${nome}.", "template_syntax") from None
    clash = MessageTemplate.objects.filter(code=data.code)
    if exclude_id:
        clash = clash.exclude(id=exclude_id)
    if clash.exists():
        raise _invalid("code", "Já existe modelo com este código.", "duplicate_code")


@transaction.atomic
def create_template(data: TemplateInput, *, actor_id: uuid.UUID) -> MessageTemplate:
    """Cria um modelo de mensagem."""
    _validate_template(data)
    template = MessageTemplate.objects.create(
        **{name: getattr(data, name) for name in _TEMPLATE_FIELDS}, created_by=actor_id, updated_by=actor_id
    )
    _audit(AuditAction.CREATE, template, None, _snapshot(template, _TEMPLATE_FIELDS))
    return template


@transaction.atomic
def update_template(template_id: uuid.UUID, data: TemplateInput, *, actor_id: uuid.UUID) -> MessageTemplate:
    """Altera um modelo. O código é estável: modelos do sistema são localizados por ele."""
    template: MessageTemplate | None = MessageTemplate.objects.select_for_update().filter(id=template_id).first()
    if template is None:
        raise NotFoundError("Modelo não encontrado.", code="template_not_found")
    if data.code != template.code:
        raise _invalid("code", "O código do modelo não pode ser alterado.", "code_immutable")
    _validate_template(data, exclude_id=template.id)
    before = _snapshot(template, _TEMPLATE_FIELDS)
    for name in _TEMPLATE_FIELDS:
        setattr(template, name, getattr(data, name))
    template.updated_by = actor_id
    template.save()
    _audit(AuditAction.UPDATE, template, before, _snapshot(template, _TEMPLATE_FIELDS))
    return template


# ------------------------------------------------------------------ assinaturas de push


@transaction.atomic
def subscribe_push(user_id: uuid.UUID, endpoint: str, p256dh: str, auth: str, user_agent: str = "") -> None:
    """Registra (ou transfere para o usuário) a assinatura do navegador."""
    from apps.communication.webpush import endpoint_allowed, keys_valid

    if not endpoint_allowed(endpoint):
        raise _invalid("endpoint", "Serviço de push não suportado.", "push_endpoint_not_allowed")
    if not keys_valid(p256dh, auth):
        raise _invalid("keys", "Chaves da assinatura inválidas.", "push_keys_invalid")
    PushSubscription.objects.update_or_create(
        endpoint=endpoint,
        defaults={"user_id": user_id, "p256dh": p256dh, "auth": auth, "user_agent": user_agent[:200]},
    )


def unsubscribe_push(user_id: uuid.UUID, endpoint: str) -> None:
    """Remove a assinatura do navegador (só as do próprio usuário)."""
    PushSubscription.objects.filter(user_id=user_id, endpoint=endpoint).delete()
