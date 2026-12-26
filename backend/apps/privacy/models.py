"""Consentimentos e pedidos dos titulares (docs/dados/modulos/privacy.md, ADR-0044)."""

from __future__ import annotations

from typing import Any, ClassVar

from django.db import models
from django.db.models import Q

from apps.core.data_classification import DataClass as D
from apps.core.models import BaseModel


class ConsentTerm(BaseModel):
    """Termo de uma finalidade. Texto novo é versão nova; as anteriores não mudam (RN-LGPD-003)."""

    purpose = models.CharField(max_length=80, db_comment="Finalidade, ex.: Uso de imagem")
    version = models.PositiveIntegerField(db_comment="Número da versão")
    body = models.TextField(db_comment="Texto apresentado ao titular ou ao responsável legal")
    published_at = models.DateTimeField(db_comment="Publicação")
    published_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que publicou")
    is_active = models.BooleanField(default=True, db_comment="Versão oferecida no portal")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        f: D.NON_PERSONAL for f in ("purpose", "version", "body", "published_at", "published_by", "is_active")
    }

    class Meta:
        db_table = "privacy_consent_term"
        db_table_comment = "Termos de consentimento, por finalidade e versão"
        ordering = ["purpose", "-version"]
        constraints = [
            models.UniqueConstraint(fields=["purpose", "version"], name="consent_term_version_uniq"),
            models.UniqueConstraint(fields=["purpose"], condition=Q(is_active=True), name="consent_term_one_active"),
        ]


class Consent(BaseModel):
    """Aceite de uma versão do termo. A revogação preserva o registro."""

    term = models.ForeignKey(ConsentTerm, on_delete=models.PROTECT, related_name="consents", db_comment="Termo")
    subject_person_id = models.UUIDField(db_index=True, db_comment="people.Person titular")
    granted_by_person_id = models.UUIDField(db_comment="people.Person que aceitou: o titular ou o responsável legal")
    granted_at = models.DateTimeField(db_comment="Aceite")
    revoked_at = models.DateTimeField(null=True, blank=True, db_comment="Revogação")
    revoked_by_user_id = models.UUIDField(null=True, blank=True, db_comment="identity.User que revogou")
    revoke_reason = models.CharField(max_length=300, blank=True, db_comment="Motivo, na revogação feita pela escola")
    evidence = models.JSONField(default=dict, db_comment="Canal, IP, navegador e hash do texto aceito")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "term": D.PERSONAL, "subject_person_id": D.PERSONAL, "granted_by_person_id": D.PERSONAL,
        "granted_at": D.PERSONAL, "revoked_at": D.PERSONAL, "revoked_by_user_id": D.NON_PERSONAL,
        "revoke_reason": D.PERSONAL, "evidence": D.RESTRICTED,
    }  # fmt: skip

    class Meta:
        db_table = "privacy_consent"
        db_table_comment = "Consentimentos dados e revogados"
        ordering = ["-granted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["term", "subject_person_id"], condition=Q(revoked_at__isnull=True), name="consent_one_active"
            ),
        ]


class DataSubjectRequest(BaseModel):
    """Pedido do titular sobre os próprios dados, com protocolo e prazo (RN-LGPD-007)."""

    class Kind(models.TextChoices):
        ACCESS = "access", "Acesso aos dados"
        CORRECTION = "correction", "Correção"
        PORTABILITY = "portability", "Portabilidade"
        ERASURE = "erasure", "Eliminação"
        INFORMATION = "information", "Informação sobre o uso dos dados"

    class Status(models.TextChoices):
        OPEN = "open", "Aberto"
        IN_PROGRESS = "in_progress", "Em atendimento"
        ANSWERED = "answered", "Atendido"
        REJECTED = "rejected", "Recusado"

    class Channel(models.TextChoices):
        PORTAL = "portal", "Portal"
        IN_PERSON = "in_person", "Recebido pela escola"

    protocol = models.CharField(max_length=16, unique=True, db_comment="Protocolo informado ao titular")
    subject_person_id = models.UUIDField(db_index=True, db_comment="people.Person titular")
    requester_person_id = models.UUIDField(
        null=True, blank=True, db_comment="people.Person que pediu no portal: o titular ou o responsável legal"
    )
    requester_user_id = models.UUIDField(
        null=True, blank=True, db_index=True, db_comment="identity.User que acompanha o pedido no portal"
    )
    channel = models.CharField(max_length=10, choices=Channel.choices, db_comment="Por onde o pedido chegou")
    kind = models.CharField(max_length=12, choices=Kind.choices, db_comment="Tipo de pedido")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN, db_comment="Situação")
    details = models.TextField(blank=True, db_comment="O que foi pedido, nas palavras do titular ou da escola")
    due_date = models.DateField(db_comment="Prazo de resposta (privacy.request_days)")
    resolution = models.TextField(blank=True, db_comment="Resposta ao titular")
    closed_at = models.DateTimeField(null=True, blank=True, db_comment="Resposta ou recusa")
    closed_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que respondeu")
    result_document_id = models.UUIDField(null=True, blank=True, db_comment="documents.Document: relatório em PDF")
    data_document_id = models.UUIDField(null=True, blank=True, db_comment="documents.Document: dados em JSON")
    result_expires_at = models.DateTimeField(null=True, blank=True, db_comment="Eliminação dos arquivos")
    erased_at = models.DateTimeField(null=True, blank=True, db_comment="Eliminação dos dados aprovada e feita")
    erasure_summary = models.JSONField(default=dict, blank=True, db_comment="O que foi eliminado e o que foi mantido")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "protocol": D.PERSONAL, "subject_person_id": D.PERSONAL, "requester_person_id": D.PERSONAL,
        "requester_user_id": D.PERSONAL, "channel": D.NON_PERSONAL, "kind": D.PERSONAL, "status": D.PERSONAL,
        "details": D.RESTRICTED, "due_date": D.PERSONAL, "resolution": D.RESTRICTED, "closed_at": D.PERSONAL,
        "closed_by": D.NON_PERSONAL, "result_document_id": D.PERSONAL, "data_document_id": D.PERSONAL,
        "result_expires_at": D.NON_PERSONAL, "erased_at": D.PERSONAL, "erasure_summary": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "privacy_data_subject_request"
        db_table_comment = "Pedidos dos titulares"
        ordering = ["due_date", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["subject_person_id", "kind"],
                condition=Q(status__in=("open", "in_progress")),
                name="request_one_running_per_kind",
            ),
        ]
        indexes = [models.Index(fields=["status", "due_date"], name="request_status_due_idx")]


class DataSubjectRequestEvent(BaseModel):
    """Passo do atendimento. Só se acrescenta: a prova do que foi feito não muda."""

    class Kind(models.TextChoices):
        OPENED = "opened", "Pedido aberto"
        STARTED = "started", "Atendimento iniciado"
        REPORT = "report", "Relatório gerado"
        ERASED = "erased", "Dados eliminados"
        ANSWERED = "answered", "Pedido atendido"
        REJECTED = "rejected", "Pedido recusado"
        FILES_PURGED = "files_purged", "Arquivos eliminados"
        ACCESS_ENDED = "access_ended", "Acesso ao portal encerrado"

    request = models.ForeignKey(
        DataSubjectRequest, on_delete=models.PROTECT, related_name="events", db_comment="Pedido"
    )
    kind = models.CharField(max_length=15, choices=Kind.choices, db_comment="Passo")
    note = models.TextField(blank=True, db_comment="Observação interna")
    actor_user_id = models.UUIDField(null=True, blank=True, db_comment="identity.User; nulo para o sistema")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "request": D.PERSONAL, "kind": D.NON_PERSONAL, "note": D.RESTRICTED, "actor_user_id": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "privacy_data_subject_request_event"
        db_table_comment = "Histórico imutável dos pedidos dos titulares"
        ordering = ["created_at"]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise TypeError("O histórico do pedido não pode ser alterado.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise TypeError("O histórico do pedido não pode ser excluído.")
