"""Matrícula (RF-MAT-005, 006 e 012; RN-MAT-001, 006 e 008; docs/dados/modulos/enrollment.md).

- ``Enrollment``: vínculo do aluno com unidade, período e turma (educação básica). Nasce
  ``pending`` (vaga reservada) e passa a ``active`` na efetivação, que publica
  ``EnrollmentConfirmed``. Pode ser cancelada antes de efetivar.
- ``SectionEnrollment``: aluno em cada turma-disciplina da turma; base do diário e das notas.
- ``DocumentRequirement`` e ``EnrollmentDocumentCheck``: documentos exigidos, dispensas e retrato.
- ``Contract``: PDF gerado do modelo e sua assinatura (eletrônica ou em papel).

- ``PreEnrollment`` e ``PreEnrollmentDocument``: pedido de vaga enviado pela internet, sem login.
- ``ReEnrollmentCampaign``: janela em que os responsáveis renovam a matrícula pelo portal.
- ``EnrollmentMovement``: transferência, trancamento, reingresso e cancelamento da matrícula efetivada.
"""

from __future__ import annotations

from typing import ClassVar

from django.db import models
from django.db.models import Q

from apps.core.data_classification import DataClass as D
from apps.core.models import BaseModel

HOLDS_SEAT = ("pending", "active", "locked")


class Enrollment(BaseModel):
    """Matrícula do aluno em um período letivo."""

    class Kind(models.TextChoices):
        NEW = "new", "Matrícula"
        RE_ENROLLMENT = "re_enrollment", "Rematrícula"

    class Status(models.TextChoices):
        PENDING = "pending", "Pendente"
        ACTIVE = "active", "Ativa"
        LOCKED = "locked", "Trancada"
        CANCELLED = "cancelled", "Cancelada"
        TRANSFERRED = "transferred", "Transferida"
        COMPLETED = "completed", "Concluída"

    student_id = models.UUIDField(db_comment="people.Student")
    unit_id = models.UUIDField(db_comment="institution.Unit")
    academic_period_id = models.UUIDField(db_comment="institution.AcademicPeriod")
    program_id = models.UUIDField(db_comment="curriculum.Program")
    curriculum_id = models.UUIDField(db_comment="curriculum.Curriculum")
    level_id = models.UUIDField(db_comment="curriculum.CurriculumLevel (série/ano)")
    class_group_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.ClassGroup (escola)")
    financial_guardian_id = models.UUIDField(db_comment="people.Person responsável financeiro (RN-CAD-004)")
    payment_plan_id = models.UUIDField(
        null=True, blank=True, db_index=True, db_comment="finance.PaymentPlan escolhido; vazio = o principal da série"
    )
    kind = models.CharField(max_length=14, choices=Kind.choices, default=Kind.NEW, db_comment="Tipo")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_comment="Situação")
    over_capacity = models.BooleanField(default=False, db_comment="Matriculado acima da capacidade (RN-MAT-001)")
    over_capacity_reason = models.TextField(blank=True, db_comment="Justificativa da vaga excedente")
    notes = models.TextField(blank=True, db_comment="Observações da secretaria")
    imported = models.BooleanField(
        default=False, db_comment="Já em vigor no sistema anterior: sem contrato nem parcelas aqui (ADR-0050)"
    )
    confirmed_at = models.DateTimeField(null=True, blank=True, db_comment="Efetivação")
    confirmed_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que efetivou")
    cancelled_at = models.DateTimeField(null=True, blank=True, db_comment="Cancelamento")
    cancel_reason = models.TextField(blank=True, db_comment="Motivo do cancelamento")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "student_id": D.PERSONAL, "unit_id": D.PERSONAL, "academic_period_id": D.PERSONAL,
        "program_id": D.PERSONAL, "curriculum_id": D.PERSONAL, "level_id": D.PERSONAL,
        "class_group_id": D.PERSONAL, "financial_guardian_id": D.PERSONAL, "payment_plan_id": D.PERSONAL,
        "kind": D.PERSONAL,
        "status": D.PERSONAL, "over_capacity": D.NON_PERSONAL, "over_capacity_reason": D.PERSONAL,
        "imported": D.NON_PERSONAL, "notes": D.PERSONAL, "confirmed_at": D.PERSONAL, "confirmed_by": D.NON_PERSONAL,
        "cancelled_at": D.PERSONAL, "cancel_reason": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "enrollment_enrollment"
        db_table_comment = "Matrículas dos alunos por período letivo"
        verbose_name = "matrícula"
        constraints = [
            models.UniqueConstraint(
                fields=["student_id", "program_id", "level_id", "academic_period_id", "unit_id"],
                condition=Q(status__in=HOLDS_SEAT),
                name="enrollment_one_current_uniq",
            ),
            models.CheckConstraint(
                condition=Q(over_capacity=False) | ~Q(over_capacity_reason=""),
                name="enrollment_over_capacity_reason",
            ),
        ]
        indexes = [
            models.Index(fields=["unit_id", "academic_period_id", "status"], name="enrollment_unit_period_idx"),
            models.Index(fields=["student_id"], name="enrollment_student_idx"),
            models.Index(fields=["class_group_id", "status"], name="enrollment_class_group_idx"),
        ]


class SectionEnrollment(BaseModel):
    """Aluno em uma turma-disciplina (base do diário, frequência e notas)."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Cursando"
        CANCELLED = "cancelled", "Cancelada"
        ENDED = "ended", "Encerrada"

    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="sections", db_comment="Matrícula"
    )
    section_id = models.UUIDField(db_comment="curriculum.Section")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_comment="Situação")
    start_date = models.DateField(db_comment="Início na turma-disciplina")
    end_date = models.DateField(null=True, blank=True, db_comment="Saída da turma-disciplina")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "enrollment": D.PERSONAL, "section_id": D.PERSONAL, "status": D.PERSONAL,
        "start_date": D.PERSONAL, "end_date": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "enrollment_section_enrollment"
        db_table_comment = "Alunos nas turmas-disciplina"
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "section_id"], condition=Q(status="active"), name="section_enrollment_uniq"
            )
        ]
        indexes = [models.Index(fields=["section_id", "status"], name="section_enrollment_section_idx")]


class Holder(models.TextChoices):
    """De quem é o documento exigido."""

    STUDENT = "student", "Aluno"
    FINANCIAL_GUARDIAN = "financial_guardian", "Responsável financeiro"


class DocumentRequirement(BaseModel):
    """Documento exigido para efetivar a matrícula (RN-MAT-006). Sem curso, vale para todos."""

    kind = models.CharField(max_length=20, db_comment="people.PersonDocument.kind")
    holder = models.CharField(max_length=20, choices=Holder.choices, db_comment="Titular do documento")
    program_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.Program (nulo = todos)")
    is_active = models.BooleanField(default=True, db_comment="Em vigor")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "kind": D.NON_PERSONAL, "holder": D.NON_PERSONAL, "program_id": D.NON_PERSONAL, "is_active": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "enrollment_document_requirement"
        db_table_comment = "Documentos exigidos para efetivar a matrícula"
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "holder", "program_id"],
                condition=Q(is_active=True),
                nulls_distinct=False,
                name="document_requirement_uniq",
            )
        ]


class EnrollmentDocumentCheck(BaseModel):
    """Dispensa justificada ou retrato da conferência no momento da efetivação (RN-MAT-006).

    Enquanto a matrícula está pendente, a situação do documento é lida do cadastro da pessoa.
    """

    class Status(models.TextChoices):
        VERIFIED = "verified", "Conferido"
        WAIVED = "waived", "Dispensado"

    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="document_checks", db_comment="Matrícula"
    )
    requirement = models.ForeignKey(
        DocumentRequirement, on_delete=models.PROTECT, related_name="+", db_comment="Exigência"
    )
    person_id = models.UUIDField(db_comment="people.Person titular")
    status = models.CharField(max_length=10, choices=Status.choices, db_comment="Resultado")
    person_document_id = models.UUIDField(null=True, blank=True, db_comment="people.PersonDocument conferido")
    reason = models.TextField(blank=True, db_comment="Justificativa da dispensa")
    checked_by = models.UUIDField(null=True, blank=True, db_comment="identity.User responsável")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "enrollment": D.PERSONAL, "requirement": D.NON_PERSONAL, "person_id": D.PERSONAL, "status": D.PERSONAL,
        "person_document_id": D.PERSONAL, "reason": D.PERSONAL, "checked_by": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "enrollment_document_check"
        db_table_comment = "Dispensas e conferências de documentos da matrícula"
        constraints = [
            models.UniqueConstraint(fields=["enrollment", "requirement"], name="document_check_uniq"),
            models.CheckConstraint(condition=~Q(status="waived") | ~Q(reason=""), name="document_waiver_reason"),
        ]


class Contract(BaseModel):
    """Contrato da matrícula: PDF gerado do modelo e assinatura eletrônica ou em papel (RF-MAT-006)."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Na fila de envio"
        SENT = "sent", "Aguardando assinatura"
        SIGNED = "signed", "Assinado"
        REFUSED = "refused", "Recusado"
        EXPIRED = "expired", "Expirado"
        FAILED = "failed", "Falha no envio"
        CANCELLED = "cancelled", "Cancelado"

    MANUAL: ClassVar[str] = "manual"
    CURRENT: ClassVar[tuple[str, ...]] = ("queued", "sent", "signed", "failed")

    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="contracts", db_comment="Matrícula"
    )
    template_id = models.UUIDField(db_comment="documents.DocumentTemplate (versão usada)")
    template_version = models.PositiveIntegerField(db_comment="Versão do modelo")
    document_id = models.UUIDField(db_comment="documents.Document: v1 gerada, v2 assinada")
    document_sha256 = models.CharField(max_length=64, db_comment="Hash do PDF enviado para assinatura")
    signer_person_id = models.UUIDField(db_comment="people.Person que assina (responsável financeiro)")
    provider = models.CharField(max_length=60, db_comment="Adaptador, ou manual (papel)")
    external_id = models.CharField(max_length=120, blank=True, db_comment="Identificador do envelope no provedor")
    status = models.CharField(max_length=10, choices=Status.choices, db_comment="Situação")
    attempts = models.PositiveSmallIntegerField(default=0, db_comment="Tentativas de envio com falha")
    next_attempt_at = models.DateTimeField(null=True, blank=True, db_comment="Próxima tentativa ou consulta")
    last_error = models.CharField(max_length=120, blank=True, db_comment="Última falha (sem dados pessoais)")
    provider_cancel_pending = models.BooleanField(default=False, db_comment="Falta cancelar no provedor")
    sent_at = models.DateTimeField(null=True, blank=True, db_comment="Envio")
    expires_at = models.DateTimeField(null=True, blank=True, db_comment="Prazo para assinar")
    signed_at = models.DateTimeField(null=True, blank=True, db_comment="Assinatura concluída")
    evidence = models.JSONField(default=dict, blank=True, db_comment="Trilha de evidências do provedor")
    cancel_reason = models.TextField(blank=True, db_comment="Motivo do cancelamento")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "enrollment": D.PERSONAL, "template_id": D.NON_PERSONAL, "template_version": D.NON_PERSONAL,
        "document_id": D.PERSONAL, "document_sha256": D.NON_PERSONAL, "signer_person_id": D.PERSONAL,
        "provider": D.NON_PERSONAL, "external_id": D.NON_PERSONAL, "status": D.PERSONAL,
        "attempts": D.NON_PERSONAL, "next_attempt_at": D.NON_PERSONAL, "last_error": D.NON_PERSONAL,
        "provider_cancel_pending": D.NON_PERSONAL, "sent_at": D.PERSONAL, "expires_at": D.PERSONAL,
        "signed_at": D.PERSONAL, "evidence": D.RESTRICTED, "cancel_reason": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "enrollment_contract"
        db_table_comment = "Contratos de prestação de serviços das matrículas"
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment"],
                condition=Q(status__in=("queued", "sent", "signed", "failed")),
                name="contract_one_current_uniq",
            ),
            models.UniqueConstraint(
                fields=["provider", "external_id"], condition=~Q(external_id=""), name="contract_external_uniq"
            ),
        ]
        indexes = [models.Index(fields=["status", "next_attempt_at"], name="contract_queue_idx")]


class PreEnrollment(BaseModel):
    """Pré-matrícula online (RF-MAT-004): dados declarados, sem vínculo com o cadastro até a conversão.

    Não reserva vaga. Os dados ficam aqui só até o expurgo (``pre_enrollments.purge_expired``).
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        SUBMITTED = "submitted", "Em análise"
        REJECTED = "rejected", "Recusada"
        CONVERTED = "converted", "Convertida em matrícula"

    class Relationship(models.TextChoices):
        MOTHER = "mother", "Mãe"
        FATHER = "father", "Pai"
        LEGAL_GUARDIAN = "legal_guardian", "Tutor(a) legal"
        GRANDPARENT = "grandparent", "Avó/Avô"
        SIBLING = "sibling", "Irmã(o)"
        STEPPARENT = "stepparent", "Madrasta/Padrasto"
        OTHER = "other", "Outro"

    protocol = models.CharField(max_length=12, unique=True, db_comment="Protocolo informado ao responsável")
    access_code_hash = models.CharField(max_length=64, db_comment="SHA-256 do código de acesso")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_comment="Situação")
    unit_id = models.UUIDField(db_comment="institution.Unit")
    academic_period_id = models.UUIDField(db_comment="institution.AcademicPeriod")
    program_id = models.UUIDField(db_comment="curriculum.Program")
    level_id = models.UUIDField(db_comment="curriculum.CurriculumLevel (série/ano pretendido)")
    preferred_shift = models.CharField(max_length=10, blank=True, db_comment="Turno de preferência")
    student_name = models.CharField(max_length=200, db_comment="Nome civil do aluno")
    student_birth_date = models.DateField(db_comment="Nascimento do aluno")
    student_cpf = models.CharField(max_length=11, blank=True, db_comment="CPF do aluno")
    guardian_name = models.CharField(max_length=200, db_comment="Nome civil do responsável")
    guardian_cpf = models.CharField(max_length=11, db_comment="CPF do responsável")
    guardian_email = models.EmailField(db_comment="E-mail do responsável")
    guardian_phone = models.CharField(max_length=13, db_comment="Celular do responsável")
    relationship = models.CharField(max_length=20, choices=Relationship.choices, db_comment="Parentesco declarado")
    submitted_at = models.DateTimeField(null=True, blank=True, db_comment="Envio para análise")
    decided_at = models.DateTimeField(null=True, blank=True, db_comment="Recusa ou conversão")
    decided_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que decidiu")
    rejection_reason = models.TextField(blank=True, db_comment="Motivo da recusa (uso interno)")
    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", db_comment="Matrícula gerada"
    )

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "protocol": D.PERSONAL, "access_code_hash": D.RESTRICTED, "status": D.PERSONAL, "unit_id": D.PERSONAL,
        "academic_period_id": D.PERSONAL, "program_id": D.PERSONAL, "level_id": D.PERSONAL,
        "preferred_shift": D.PERSONAL, "student_name": D.PERSONAL, "student_birth_date": D.PERSONAL,
        "student_cpf": D.RESTRICTED, "guardian_name": D.PERSONAL, "guardian_cpf": D.RESTRICTED,
        "guardian_email": D.PERSONAL, "guardian_phone": D.PERSONAL, "relationship": D.PERSONAL,
        "submitted_at": D.PERSONAL, "decided_at": D.PERSONAL, "decided_by": D.NON_PERSONAL,
        "rejection_reason": D.PERSONAL, "enrollment": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "enrollment_pre_enrollment"
        db_table_comment = "Pré-matrículas enviadas pela internet"
        verbose_name = "pré-matrícula"
        constraints = [
            models.CheckConstraint(
                condition=~Q(status="rejected") | ~Q(rejection_reason=""), name="pre_enrollment_rejection_reason"
            )
        ]
        indexes = [models.Index(fields=["unit_id", "status", "submitted_at"], name="pre_enrollment_queue_idx")]


class PreEnrollmentDocument(BaseModel):
    """Arquivo enviado com a pré-matrícula; na conversão, passa para o cadastro da pessoa."""

    pre_enrollment = models.ForeignKey(
        PreEnrollment, on_delete=models.CASCADE, related_name="documents", db_comment="Pré-matrícula"
    )
    kind = models.CharField(max_length=20, db_comment="people.PersonDocument.kind")
    holder = models.CharField(max_length=20, choices=Holder.choices, db_comment="Titular do documento")
    document_id = models.UUIDField(db_comment="documents.Document")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "pre_enrollment": D.PERSONAL, "kind": D.PERSONAL, "holder": D.PERSONAL, "document_id": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "enrollment_pre_enrollment_document"
        db_table_comment = "Documentos enviados com a pré-matrícula"
        constraints = [
            models.UniqueConstraint(fields=["pre_enrollment", "kind", "holder"], name="pre_enrollment_document_uniq")
        ]


class ReEnrollmentCampaign(BaseModel):
    """Campanha de rematrícula de uma unidade: de um período letivo para o seguinte (RF-MAT-007)."""

    unit_id = models.UUIDField(db_comment="institution.Unit")
    from_period_id = models.UUIDField(db_comment="institution.AcademicPeriod atual")
    to_period_id = models.UUIDField(db_comment="institution.AcademicPeriod de destino")
    opens_on = models.DateField(db_comment="Primeiro dia no portal")
    closes_on = models.DateField(db_comment="Último dia no portal")
    closed_at = models.DateTimeField(null=True, blank=True, db_comment="Encerramento antecipado")

    class Meta:
        db_table = "enrollment_re_enrollment_campaign"
        db_table_comment = "Campanhas de rematrícula online"
        verbose_name = "campanha de rematrícula"
        constraints = [
            models.UniqueConstraint(
                fields=["unit_id", "from_period_id"], condition=Q(closed_at__isnull=True), name="campaign_one_open_uniq"
            ),
            models.CheckConstraint(condition=Q(closes_on__gte=models.F("opens_on")), name="campaign_window_valid"),
        ]


class EnrollmentMovement(BaseModel):
    """Movimentação da matrícula efetivada (HU-MAT-005). Nunca é editada: correção é outra movimentação."""

    class Kind(models.TextChoices):
        INTERNAL_TRANSFER = "internal_transfer", "Transferência interna"
        EXTERNAL_TRANSFER = "external_transfer", "Transferência para outra escola"
        LOCK = "lock", "Trancamento"
        RETURN = "return", "Reingresso"
        CANCEL = "cancel", "Cancelamento"

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Agendada"
        APPLIED = "applied", "Efetivada"
        WITHDRAWN = "withdrawn", "Desfeita"

    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="movements", db_comment="Matrícula"
    )
    kind = models.CharField(max_length=20, choices=Kind.choices, db_comment="Tipo")
    status = models.CharField(max_length=10, choices=Status.choices, db_comment="Situação")
    effective_date = models.DateField(db_comment="Data de efetivação (RN-MAT-005)")
    reason = models.TextField(db_comment="Motivo")
    unit_id = models.UUIDField(db_comment="institution.Unit de origem")
    class_group_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.ClassGroup de origem")
    to_unit_id = models.UUIDField(null=True, blank=True, db_comment="institution.Unit de destino")
    to_class_group_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.ClassGroup de destino")
    destination_school = models.CharField(max_length=200, blank=True, db_comment="Escola de destino")
    applied_at = models.DateTimeField(null=True, blank=True, db_comment="Quando os efeitos foram aplicados")
    document_id = models.UUIDField(null=True, blank=True, db_comment="documents.Document: declaração")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "enrollment": D.PERSONAL, "kind": D.PERSONAL, "status": D.PERSONAL, "effective_date": D.PERSONAL,
        "reason": D.PERSONAL, "unit_id": D.PERSONAL, "class_group_id": D.PERSONAL, "to_unit_id": D.PERSONAL,
        "to_class_group_id": D.PERSONAL, "destination_school": D.PERSONAL, "applied_at": D.PERSONAL,
        "document_id": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "enrollment_movement"
        db_table_comment = "Movimentações das matrículas efetivadas"
        verbose_name = "movimentação"
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment"], condition=Q(status="scheduled"), name="movement_one_scheduled_uniq"
            ),
            models.CheckConstraint(condition=~Q(reason=""), name="movement_reason_required"),
        ]
        indexes = [
            models.Index(fields=["unit_id", "effective_date"], name="movement_unit_date_idx"),
            models.Index(fields=["status", "effective_date"], name="movement_due_idx"),
        ]
