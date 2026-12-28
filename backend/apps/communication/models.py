"""Comunicados segmentados, confirmação de leitura e notificações (RF-COM-001 a 003).

- ``Announcement``: comunicado com público definido por unidades, perfis e turmas. Na publicação,
  o público é resolvido e gravado em ``AnnouncementRecipient`` (fotografia do momento: quem entra
  depois não recebe; quem sai continua com o registro de leitura).
- ``MessageTemplate``: modelos de mensagem por canal com variáveis ``${nome}``.
- ``NotificationPreference``: preferência por usuário, categoria e canal. Sem registro = ativo.
- ``EmailDelivery``: fila e histórico de envios de e-mail (o endereço é resolvido no envio).
"""

from __future__ import annotations

from typing import ClassVar

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from apps.core.data_classification import DataClass
from apps.core.models import BaseModel


class Channel(models.TextChoices):
    EMAIL = "email", "E-mail"
    PUSH = "push", "Push"


class Category(models.TextChoices):
    ANNOUNCEMENT = "announcement", "Comunicados"
    ATTENDANCE = "attendance", "Alertas de frequência"
    GRADES = "grades", "Correções de resultado"
    PAYMENTS = "payments", "Pagamentos"
    BILLING = "billing", "Lembretes de pagamento"
    EXAMS = "exams", "Calendário de provas"
    PRIVACY = "privacy", "Privacidade e dados pessoais"
    OCCURRENCES = "occurrences", "Ocorrências"


class MessageTemplate(BaseModel):
    """Modelo de mensagem reutilizável (assunto e corpo com variáveis ``${nome}``)."""

    code = models.CharField(max_length=60, unique=True, db_comment="Código estável usado pelo sistema")
    name = models.CharField(max_length=120)
    channel = models.CharField(max_length=10, choices=Channel.choices, default=Channel.EMAIL)
    subject = models.CharField(max_length=200, blank=True, db_comment="Assunto (e-mail) ou título (push)")
    body = models.TextField(db_comment="Corpo em texto com variáveis ${nome}")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "communication_message_template"
        db_table_comment = "Modelos de mensagem de e-mail e push"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.code


class Announcement(BaseModel):
    """Comunicado institucional segmentado (RF-COM-001)."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        PUBLISHED = "published", "Publicado"
        ARCHIVED = "archived", "Arquivado"

    title = models.CharField(max_length=160)
    body = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    unit_ids = ArrayField(
        models.UUIDField(), default=list, blank=True, db_comment="institution.Unit; vazio = todas as unidades"
    )
    role_codes = ArrayField(
        models.CharField(max_length=40), default=list, blank=True, db_comment="access.Role.code; vazio = todos"
    )
    class_group_ids = ArrayField(
        models.UUIDField(), default=list, blank=True, db_comment="curriculum.ClassGroup; restringe aos docentes"
    )
    requires_ack = models.BooleanField(default=False, db_comment="Exige confirmação de leitura")
    send_email = models.BooleanField(default=True, db_comment="Notificar por e-mail na publicação")
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que publicou")
    expires_on = models.DateField(null=True, blank=True, db_comment="Some da caixa de entrada após a data")
    recipients_total = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "communication_announcement"
        db_table_comment = "Comunicados institucionais segmentados"
        indexes = [models.Index(fields=["status", "-published_at"], name="announcement_status_idx")]

    def __str__(self) -> str:
        return self.title


class AnnouncementRecipient(models.Model):
    """Destinatário de um comunicado publicado, com leitura e confirmação."""

    id = models.BigAutoField(primary_key=True)
    announcement = models.ForeignKey(Announcement, on_delete=models.CASCADE, related_name="recipients")
    user_id = models.UUIDField(db_comment="identity.User")
    delivered_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "announcement": DataClass.PERSONAL,
        "user_id": DataClass.PERSONAL,
        "delivered_at": DataClass.PERSONAL,
        "read_at": DataClass.PERSONAL,
        "acknowledged_at": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "communication_announcement_recipient"
        db_table_comment = "Destinatários dos comunicados e confirmações de leitura"
        constraints = [models.UniqueConstraint(fields=["announcement", "user_id"], name="announcement_recipient_uniq")]
        indexes = [models.Index(fields=["user_id", "-delivered_at"], name="ann_recipient_user_idx")]

    def __str__(self) -> str:
        return f"{self.announcement_id}:{self.user_id}"


class NotificationPreference(models.Model):
    """Canal desativado ou reativado pelo usuário para uma categoria (RF-COM-003)."""

    id = models.BigAutoField(primary_key=True)
    user_id = models.UUIDField(db_comment="identity.User")
    category = models.CharField(max_length=30, choices=Category.choices)
    channel = models.CharField(max_length=10, choices=Channel.choices)
    enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user_id": DataClass.PERSONAL,
        "category": DataClass.PERSONAL,
        "channel": DataClass.PERSONAL,
        "enabled": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "communication_notification_preference"
        db_table_comment = "Preferências de notificação por usuário, categoria e canal"
        constraints = [
            models.UniqueConstraint(fields=["user_id", "category", "channel"], name="notification_preference_uniq")
        ]

    def __str__(self) -> str:
        return f"{self.user_id}:{self.category}:{self.channel}"


class EmailDelivery(BaseModel):
    """E-mail a enviar ou enviado. O endereço não é gravado: é resolvido no envio."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pendente"
        SENT = "sent", "Enviado"
        FAILED = "failed", "Falhou"
        SKIPPED = "skipped", "Descartado"

    user_id = models.UUIDField(db_comment="identity.User destinatário")
    category = models.CharField(max_length=30, choices=Category.choices)
    source_type = models.CharField(max_length=60, db_comment="Entidade de origem (ex.: communication.Announcement)")
    source_id = models.UUIDField()
    subject = models.CharField(max_length=200)
    body = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)
    provider_message_id = models.CharField(max_length=200, blank=True)
    last_error = models.CharField(max_length=500, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user_id": DataClass.PERSONAL,
        "category": DataClass.PERSONAL,
        "source_type": DataClass.PERSONAL,
        "source_id": DataClass.PERSONAL,
        "subject": DataClass.PERSONAL,
        "body": DataClass.PERSONAL,
        "status": DataClass.PERSONAL,
        "attempts": DataClass.PERSONAL,
        "sent_at": DataClass.PERSONAL,
        "provider_message_id": DataClass.PERSONAL,
        "last_error": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "communication_email_delivery"
        db_table_comment = "Fila e histórico de e-mails de notificação"
        constraints = [
            models.UniqueConstraint(fields=["source_type", "source_id", "user_id"], name="email_delivery_uniq")
        ]
        indexes = [
            models.Index(fields=["created_at"], condition=Q(status="pending"), name="email_delivery_pending_idx")
        ]

    def __str__(self) -> str:
        return f"{self.source_type}:{self.user_id}"


class PushSubscription(BaseModel):
    """Assinatura Web Push de um navegador (RF-COM-002, ADR-0019). Removida quando o serviço responde 404/410."""

    user_id = models.UUIDField(db_comment="identity.User")
    endpoint = models.URLField(max_length=1000, unique=True, db_comment="URL do serviço de push do navegador")
    p256dh = models.CharField(max_length=200, db_comment="Chave pública do navegador (base64url)")
    auth = models.CharField(max_length=60, db_comment="Segredo de autenticação (base64url)")
    user_agent = models.CharField(max_length=200, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user_id": DataClass.PERSONAL,
        "endpoint": DataClass.PERSONAL,
        "p256dh": DataClass.PERSONAL,
        "auth": DataClass.RESTRICTED,
        "user_agent": DataClass.PERSONAL,
        "last_success_at": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "communication_push_subscription"
        db_table_comment = "Assinaturas Web Push dos navegadores"
        indexes = [models.Index(fields=["user_id"], name="push_subscription_user_idx")]

    def __str__(self) -> str:
        return f"{self.user_id}"


class PushDelivery(BaseModel):
    """Notificação push a enviar ou enviada a todos os navegadores do usuário."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pendente"
        SENT = "sent", "Enviado"
        FAILED = "failed", "Falhou"
        SKIPPED = "skipped", "Descartado"

    user_id = models.UUIDField(db_comment="identity.User destinatário")
    category = models.CharField(max_length=30, choices=Category.choices)
    source_type = models.CharField(max_length=60)
    source_id = models.UUIDField()
    title = models.CharField(max_length=120)
    body = models.CharField(max_length=240, db_comment="Resumo curto, sem dados sensíveis")
    url = models.CharField(max_length=200, db_comment="Caminho aberto ao tocar a notificação")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=500, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user_id": DataClass.PERSONAL,
        "category": DataClass.PERSONAL,
        "source_type": DataClass.PERSONAL,
        "source_id": DataClass.PERSONAL,
        "title": DataClass.PERSONAL,
        "body": DataClass.PERSONAL,
        "url": DataClass.PERSONAL,
        "status": DataClass.PERSONAL,
        "attempts": DataClass.PERSONAL,
        "sent_at": DataClass.PERSONAL,
        "last_error": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "communication_push_delivery"
        db_table_comment = "Fila e histórico de notificações push"
        constraints = [
            models.UniqueConstraint(fields=["source_type", "source_id", "user_id"], name="push_delivery_uniq")
        ]
        indexes = [models.Index(fields=["created_at"], condition=Q(status="pending"), name="push_delivery_pending_idx")]

    def __str__(self) -> str:
        return f"{self.source_type}:{self.user_id}"
