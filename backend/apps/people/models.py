"""Pessoas e seus papéis: aluno, responsável, professor e funcionário (docs/dados/modulos/people.md).

Desvios do documento de dados (registrados em ``docs/dados/modulos/people.md``):

- o índice trigram de ``full_name`` é criado na migração só quando a extensão ``pg_trgm`` existe;
  sem ela (ambiente local), a busca usa ``ILIKE`` sem índice;
- ``PersonDocument`` guarda só a referência ao arquivo; o arquivo e as versões ficam em ``documents``.
"""

from __future__ import annotations

from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.data_classification import DataClass as D
from apps.core.fields import EncryptedTextField
from apps.core.models.base import BaseModel, SoftDeleteModel


class Person(SoftDeleteModel):
    """Pessoa natural cadastrada no tenant (cadastro único — RF-CAD-001, RN-CAD-008)."""

    class Sex(models.TextChoices):
        FEMALE = "female", "Feminino"
        MALE = "male", "Masculino"
        NOT_INFORMED = "not_informed", "Não informado"

    class RaceColor(models.TextChoices):
        # Categorias do IBGE; a coleta e a base legal estão marcadas A VALIDAR.
        WHITE = "white", "Branca"
        BLACK = "black", "Preta"
        BROWN = "brown", "Parda"
        YELLOW = "yellow", "Amarela"
        INDIGENOUS = "indigenous", "Indígena"
        NOT_DECLARED = "not_declared", "Não declarada"

    full_name = models.CharField(max_length=200, db_comment="Nome civil")
    social_name = models.CharField(max_length=200, blank=True, db_comment="Nome social; prevalece na exibição")
    birth_date = models.DateField(null=True, blank=True, db_comment="Data de nascimento")
    sex = models.CharField(max_length=15, choices=Sex.choices, default=Sex.NOT_INFORMED, db_comment="Sexo")
    race_color = models.CharField(
        max_length=15, choices=RaceColor.choices, default=RaceColor.NOT_DECLARED, db_comment="Cor/raça (IBGE)"
    )
    nationality = models.CharField(max_length=2, default="BR", db_comment="Nacionalidade (ISO 3166-1 alfa-2)")
    birth_city_ibge = models.CharField(max_length=7, blank=True, db_comment="Município de nascimento (IBGE)")
    birth_state = models.CharField(max_length=2, blank=True, db_comment="UF de nascimento")
    cpf = models.CharField(max_length=11, null=True, blank=True, db_comment="CPF (somente dígitos)")
    rg_number = models.CharField(max_length=20, blank=True, db_comment="Número do RG")
    rg_issuer = models.CharField(max_length=20, blank=True, db_comment="Órgão emissor do RG")
    rg_state = models.CharField(max_length=2, blank=True, db_comment="UF do RG")
    mother_name = models.CharField(max_length=200, blank=True, db_comment="Nome da mãe")
    father_name = models.CharField(max_length=200, blank=True, db_comment="Nome do pai")
    email = models.CharField(max_length=254, blank=True, db_comment="E-mail pessoal")
    photo_document_id = models.UUIDField(null=True, blank=True, db_comment="documents.Document da foto")
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        db_comment="Identidade global vinculada (ADR-0004)",
    )
    anonymized_at = models.DateTimeField(null=True, blank=True, db_comment="Data da anonimização (RN-LGPD-004)")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "full_name": D.PERSONAL, "social_name": D.PERSONAL, "birth_date": D.PERSONAL, "sex": D.PERSONAL,
        "race_color": D.SENSITIVE, "nationality": D.PERSONAL, "birth_city_ibge": D.PERSONAL,
        "birth_state": D.PERSONAL, "cpf": D.RESTRICTED, "rg_number": D.RESTRICTED, "rg_issuer": D.RESTRICTED,
        "rg_state": D.RESTRICTED, "mother_name": D.RESTRICTED, "father_name": D.RESTRICTED, "email": D.PERSONAL,
        "photo_document_id": D.PERSONAL, "user": D.PERSONAL, "anonymized_at": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "people_person"
        db_table_comment = "Cadastro único de pessoas do tenant"
        verbose_name = "pessoa"
        constraints = [
            models.UniqueConstraint(
                fields=["cpf"], condition=Q(cpf__isnull=False, deleted_at__isnull=True), name="person_cpf_uniq"
            ),
        ]
        indexes = [models.Index(fields=["birth_date"], name="person_birth_date_idx")]

    def __str__(self) -> str:
        return self.display_name

    @property
    def display_name(self) -> str:
        """Nome de exibição: nome social quando informado."""
        return self.social_name or self.full_name


class PersonContact(BaseModel):
    """Telefone, e-mail ou outro meio de contato."""

    class Kind(models.TextChoices):
        MOBILE = "mobile", "Celular"
        PHONE = "phone", "Telefone fixo"
        EMAIL = "email", "E-mail"
        WHATSAPP = "whatsapp", "WhatsApp"

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="contacts", db_comment="Pessoa")
    kind = models.CharField(max_length=10, choices=Kind.choices, db_comment="Tipo de contato")
    value = models.CharField(max_length=254, db_comment="Número ou endereço")
    is_primary = models.BooleanField(default=False, db_comment="Principal do tipo")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "person": D.PERSONAL, "kind": D.NON_PERSONAL, "value": D.PERSONAL, "is_primary": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "people_person_contact"
        db_table_comment = "Contatos das pessoas"
        constraints = [
            models.UniqueConstraint(
                fields=["person", "kind"], condition=Q(is_primary=True), name="contact_one_primary_per_kind"
            )
        ]


class Address(BaseModel):
    """Endereço da pessoa."""

    class Kind(models.TextChoices):
        RESIDENTIAL = "residential", "Residencial"
        COMMERCIAL = "commercial", "Comercial"
        BILLING = "billing", "Cobrança"

    class Zone(models.TextChoices):
        URBAN = "urban", "Urbana"
        RURAL = "rural", "Rural"

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="addresses", db_comment="Pessoa")
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.RESIDENTIAL, db_comment="Tipo")
    postal_code = models.CharField(max_length=8, db_comment="CEP (somente dígitos)")
    street = models.CharField(max_length=150, db_comment="Logradouro")
    number = models.CharField(max_length=20, db_comment="Número")
    complement = models.CharField(max_length=80, blank=True, db_comment="Complemento")
    district = models.CharField(max_length=80, db_comment="Bairro")
    city_ibge_code = models.CharField(max_length=7, blank=True, db_comment="Município (IBGE)")
    city_name = models.CharField(max_length=80, db_comment="Município")
    state = models.CharField(max_length=2, db_comment="UF")
    zone = models.CharField(max_length=10, choices=Zone.choices, blank=True, db_comment="Zona (censo)")
    is_primary = models.BooleanField(default=False, db_comment="Endereço principal")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        f: D.RESTRICTED
        for f in ("person", "kind", "postal_code", "street", "number", "complement", "district",
                  "city_ibge_code", "city_name", "state", "zone", "is_primary")
    }  # fmt: skip

    class Meta:
        db_table = "people_address"
        db_table_comment = "Endereços das pessoas"
        constraints = [
            models.UniqueConstraint(fields=["person"], condition=Q(is_primary=True), name="address_one_primary")
        ]


class Student(SoftDeleteModel):
    """Papel de aluno de uma pessoa (RF-CAD-003)."""

    class Status(models.TextChoices):
        PROSPECT = "prospect", "Candidato"
        ACTIVE = "active", "Ativo"
        INACTIVE = "inactive", "Inativo"
        GRADUATED = "graduated", "Concluinte"
        TRANSFERRED = "transferred", "Transferido"

    person = models.OneToOneField(Person, on_delete=models.PROTECT, related_name="student", db_comment="Pessoa")
    registration_number = models.CharField(max_length=30, db_comment="RA")
    unit = models.ForeignKey(
        "institution.Unit", on_delete=models.PROTECT, related_name="+", db_comment="Unidade de vínculo principal"
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PROSPECT, db_comment="Situação")
    is_complete = models.BooleanField(
        default=False, db_comment="Cadastro completo (inclui responsável legal se menor — RN-CAD-003)"
    )
    previous_school = models.CharField(max_length=200, blank=True, db_comment="Escola anterior")
    inep_student_code = models.CharField(max_length=12, blank=True, db_comment="ID do aluno no Educacenso")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "person": D.PERSONAL, "registration_number": D.PERSONAL, "unit": D.PERSONAL, "status": D.PERSONAL,
        "is_complete": D.NON_PERSONAL, "previous_school": D.PERSONAL, "inep_student_code": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "people_student"
        db_table_comment = "Papel de aluno"
        verbose_name = "aluno"
        constraints = [
            models.UniqueConstraint(
                fields=["registration_number"], condition=Q(deleted_at__isnull=True), name="student_registration_uniq"
            )
        ]
        indexes = [models.Index(fields=["unit", "status"], name="student_unit_status_idx")]


class GuardianshipLink(SoftDeleteModel):
    """Vínculo entre aluno e responsável, com papéis e restrições (RF-CAD-004, RN-CAD-005)."""

    class Relationship(models.TextChoices):
        MOTHER = "mother", "Mãe"
        FATHER = "father", "Pai"
        LEGAL_GUARDIAN = "legal_guardian", "Tutor(a) legal"
        GRANDPARENT = "grandparent", "Avó/Avô"
        SIBLING = "sibling", "Irmã(o)"
        STEPPARENT = "stepparent", "Madrasta/Padrasto"
        SELF = "self", "O próprio aluno"
        OTHER = "other", "Outro"

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="guardianships", db_comment="Aluno")
    guardian = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="guardianships", db_comment="Pessoa responsável"
    )
    relationship = models.CharField(max_length=20, choices=Relationship.choices, db_comment="Parentesco")
    is_legal_guardian = models.BooleanField(default=False, db_comment="Responsável legal")
    is_pedagogical = models.BooleanField(default=True, db_comment="Responsável pedagógico")
    is_financial = models.BooleanField(default=False, db_comment="Responsável financeiro padrão sugerido na matrícula")
    lives_with_student = models.BooleanField(default=False, db_comment="Reside com o aluno")
    access_restricted = models.BooleanField(default=False, db_comment="Acesso restrito por decisão (RN-CAD-005)")
    restriction_reason = models.TextField(blank=True, db_comment="Motivo da restrição")
    restriction_document_id = models.UUIDField(null=True, blank=True, db_comment="Documento da decisão")
    valid_from = models.DateField(null=True, blank=True, db_comment="Início do vínculo")
    valid_until = models.DateField(null=True, blank=True, db_comment="Fim do vínculo")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "student": D.PERSONAL, "guardian": D.PERSONAL, "relationship": D.PERSONAL,
        "is_legal_guardian": D.PERSONAL, "is_pedagogical": D.PERSONAL, "is_financial": D.PERSONAL,
        "lives_with_student": D.PERSONAL, "access_restricted": D.RESTRICTED, "restriction_reason": D.RESTRICTED,
        "restriction_document_id": D.RESTRICTED, "valid_from": D.PERSONAL, "valid_until": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "people_guardianship_link"
        db_table_comment = "Vínculos entre alunos e responsáveis"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "guardian"], condition=Q(deleted_at__isnull=True), name="guardianship_uniq"
            ),
            models.CheckConstraint(
                condition=Q(access_restricted=False) | Q(restriction_document_id__isnull=False),
                name="guardianship_restriction_requires_document",
            ),
        ]
        indexes = [models.Index(fields=["guardian"], name="guardianship_guardian_idx")]


class Teacher(SoftDeleteModel):
    """Papel de professor (RF-CAD-009)."""

    class Degree(models.TextChoices):
        HIGH_SCHOOL = "high_school", "Ensino médio / magistério"
        BACHELOR = "bachelor", "Graduação"
        SPECIALIST = "specialist", "Especialização"
        MASTER = "master", "Mestrado"
        DOCTORATE = "doctorate", "Doutorado"

    class Regime(models.TextChoices):
        HOURLY = "hourly", "Horista"
        PART_TIME = "part_time", "Tempo parcial"
        FULL_TIME = "full_time", "Tempo integral"

    person = models.OneToOneField(Person, on_delete=models.PROTECT, related_name="teacher", db_comment="Pessoa")
    highest_degree = models.CharField(max_length=12, choices=Degree.choices, db_comment="Maior titulação")
    regime = models.CharField(max_length=10, choices=Regime.choices, db_comment="Regime de trabalho")
    contracted_weekly_hours = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True, db_comment="Carga horária semanal contratada"
    )
    lattes_url = models.URLField(blank=True, db_comment="Currículo Lattes")
    is_active = models.BooleanField(default=True, db_comment="Professor em atividade")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "person": D.PERSONAL, "highest_degree": D.PERSONAL, "regime": D.PERSONAL,
        "contracted_weekly_hours": D.PERSONAL, "lattes_url": D.PERSONAL, "is_active": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "people_teacher"
        db_table_comment = "Papel de professor"
        verbose_name = "professor"


class TeacherQualification(BaseModel):
    """Formação acadêmica do professor."""

    teacher = models.ForeignKey(
        Teacher, on_delete=models.CASCADE, related_name="qualifications", db_comment="Professor"
    )
    degree = models.CharField(max_length=12, choices=Teacher.Degree.choices, db_comment="Nível")
    course_name = models.CharField(max_length=150, db_comment="Curso")
    institution_name = models.CharField(max_length=150, db_comment="Instituição")
    completion_year = models.PositiveSmallIntegerField(null=True, blank=True, db_comment="Ano de conclusão")
    certificate_document_id = models.UUIDField(null=True, blank=True, db_comment="documents.Document do diploma")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        f: D.PERSONAL
        for f in ("teacher", "degree", "course_name", "institution_name", "completion_year",
                  "certificate_document_id")
    }  # fmt: skip

    class Meta:
        db_table = "people_teacher_qualification"
        db_table_comment = "Formação dos professores"


class Staff(SoftDeleteModel):
    """Papel de funcionário (RF-CAD-010)."""

    person = models.OneToOneField(Person, on_delete=models.PROTECT, related_name="staff", db_comment="Pessoa")
    unit = models.ForeignKey(
        "institution.Unit", on_delete=models.PROTECT, related_name="+", db_comment="Unidade de lotação"
    )
    job_title = models.CharField(max_length=100, db_comment="Cargo")
    department = models.CharField(max_length=100, blank=True, db_comment="Setor")
    hired_on = models.DateField(null=True, blank=True, db_comment="Data de admissão")
    is_active = models.BooleanField(default=True, db_comment="Funcionário em atividade")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "person": D.PERSONAL, "unit": D.PERSONAL, "job_title": D.PERSONAL, "department": D.PERSONAL,
        "hired_on": D.PERSONAL, "is_active": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "people_staff"
        db_table_comment = "Papel de funcionário"
        verbose_name = "funcionário"


class HealthRecord(BaseModel):
    """Ficha de saúde (dado sensível — RN-CAD-006)."""

    person = models.OneToOneField(Person, on_delete=models.CASCADE, related_name="health_record", db_comment="Pessoa")
    blood_type = models.CharField(max_length=3, blank=True, db_comment="Tipo sanguíneo")
    allergies = EncryptedTextField(blank=True, db_comment="Alergias, cifradas")
    continuous_medications = EncryptedTextField(blank=True, db_comment="Medicamentos de uso contínuo, cifrados")
    dietary_restrictions = EncryptedTextField(blank=True, db_comment="Restrições alimentares, cifradas")
    health_plan_name = models.CharField(max_length=100, blank=True, db_comment="Plano de saúde")
    health_plan_number = models.CharField(max_length=40, blank=True, db_comment="Número da carteirinha")
    clinical_notes = EncryptedTextField(blank=True, db_comment="Observações clínicas, cifradas")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        f: D.SENSITIVE
        for f in ("person", "blood_type", "allergies", "continuous_medications", "dietary_restrictions",
                  "health_plan_name", "health_plan_number", "clinical_notes")
    }  # fmt: skip

    class Meta:
        db_table = "people_health_record"
        db_table_comment = "Fichas de saúde (dado sensível)"


class EmergencyContact(BaseModel):
    """Contato para emergências."""

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="emergency_contacts", db_comment="Pessoa")
    name = models.CharField(max_length=150, db_comment="Nome")
    relationship = models.CharField(max_length=60, db_comment="Relação com a pessoa")
    phone = models.CharField(max_length=20, db_comment="Telefone")
    priority = models.PositiveSmallIntegerField(default=1, db_comment="Ordem de acionamento")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        f: D.PERSONAL for f in ("person", "name", "relationship", "phone", "priority")
    }

    class Meta:
        db_table = "people_emergency_contact"
        db_table_comment = "Contatos de emergência"
        constraints = [models.UniqueConstraint(fields=["person", "priority"], name="emergency_contact_priority_uniq")]


class SpecialNeed(BaseModel):
    """Deficiência, transtorno ou altas habilidades (dado sensível)."""

    class Category(models.TextChoices):
        # Lista inicial; alinhamento ao Censo Escolar A VALIDAR (AV-07).
        PHYSICAL = "physical", "Deficiência física"
        VISUAL = "visual", "Deficiência visual"
        HEARING = "hearing", "Deficiência auditiva"
        INTELLECTUAL = "intellectual", "Deficiência intelectual"
        MULTIPLE = "multiple", "Deficiência múltipla"
        AUTISM = "autism", "Transtorno do espectro autista"
        GIFTED = "gifted", "Altas habilidades/superdotação"
        OTHER = "other", "Outra"

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="special_needs", db_comment="Pessoa")
    category = models.CharField(max_length=15, choices=Category.choices, db_comment="Categoria")
    diagnosis_description = EncryptedTextField(blank=True, db_comment="Descrição do diagnóstico, cifrada")
    cid_code = EncryptedTextField(blank=True, db_comment="CID, cifrado")
    has_medical_report = models.BooleanField(default=False, db_comment="Possui laudo")
    report_document_id = models.UUIDField(null=True, blank=True, db_comment="documents.Document do laudo")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        f: D.SENSITIVE
        for f in ("person", "category", "diagnosis_description", "cid_code", "has_medical_report",
                  "report_document_id")
    }  # fmt: skip

    class Meta:
        db_table = "people_special_need"
        db_table_comment = "Necessidades especiais (dado sensível)"


class PedagogicalAccommodation(BaseModel):
    """Adaptação pedagógica visível ao professor, redigida sem diagnóstico (perfis.md, nota 3)."""

    class AppliesTo(models.TextChoices):
        ASSESSMENT = "assessment", "Avaliações"
        CLASSROOM = "classroom", "Sala de aula"
        BOTH = "both", "Ambos"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="accommodations", db_comment="Aluno")
    description = models.TextField(db_comment="Adaptação, sem diagnóstico")
    applies_to = models.CharField(
        max_length=12, choices=AppliesTo.choices, default=AppliesTo.BOTH, db_comment="Onde se aplica"
    )
    is_active = models.BooleanField(default=True, db_comment="Adaptação vigente")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "student": D.SENSITIVE, "description": D.SENSITIVE, "applies_to": D.SENSITIVE, "is_active": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "people_pedagogical_accommodation"
        db_table_comment = "Adaptações pedagógicas"


class AuthorizedPickup(BaseModel):
    """Pessoa autorizada a buscar o aluno (educação básica — RF-CAD-008)."""

    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name="authorized_pickups", db_comment="Aluno"
    )
    name = models.CharField(max_length=150, db_comment="Nome")
    document_number = models.CharField(max_length=30, db_comment="Documento de identificação")
    relationship = models.CharField(max_length=60, db_comment="Relação com o aluno")
    photo_document_id = models.UUIDField(null=True, blank=True, db_comment="documents.Document da foto")
    valid_until = models.DateField(null=True, blank=True, db_comment="Validade da autorização")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        f: D.RESTRICTED
        for f in ("student", "name", "document_number", "relationship", "photo_document_id", "valid_until")
    }

    class Meta:
        db_table = "people_authorized_pickup"
        db_table_comment = "Autorizados a buscar o aluno"


class PersonDocument(BaseModel):
    """Documento digitalizado da pessoa, com conferência pela secretaria (RF-CAD-011, HU-CAD-006)."""

    class Kind(models.TextChoices):
        RG = "rg", "RG"
        CPF = "cpf", "CPF"
        BIRTH_CERTIFICATE = "birth_certificate", "Certidão de nascimento"
        PROOF_OF_ADDRESS = "proof_of_address", "Comprovante de residência"
        SCHOOL_TRANSCRIPT = "school_transcript", "Histórico escolar"
        VACCINATION_CARD = "vaccination_card", "Carteira de vacinação"
        MEDICAL_REPORT = "medical_report", "Laudo médico"
        COURT_ORDER = "court_order", "Decisão judicial"
        OTHER = "other", "Outro"

    class Status(models.TextChoices):
        PENDING = "pending", "Pendente de conferência"
        VERIFIED = "verified", "Conferido"
        REJECTED = "rejected", "Rejeitado"

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="documents", db_comment="Pessoa")
    kind = models.CharField(max_length=20, choices=Kind.choices, db_comment="Tipo de documento")
    number = models.CharField(max_length=40, blank=True, db_comment="Número do documento")
    document_id = models.UUIDField(db_comment="documents.Document (arquivo versionado)")
    issued_on = models.DateField(null=True, blank=True, db_comment="Data de emissão")
    expires_on = models.DateField(null=True, blank=True, db_comment="Validade")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_comment="Conferência")
    verified_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que conferiu")
    verified_at = models.DateTimeField(null=True, blank=True, db_comment="Data da conferência")
    rejection_reason = models.CharField(max_length=300, blank=True, db_comment="Motivo da rejeição")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "person": D.PERSONAL, "kind": D.PERSONAL, "number": D.RESTRICTED, "document_id": D.PERSONAL,
        "issued_on": D.PERSONAL, "expires_on": D.PERSONAL, "status": D.NON_PERSONAL,
        "verified_by": D.NON_PERSONAL, "verified_at": D.NON_PERSONAL, "rejection_reason": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "people_person_document"
        db_table_comment = "Documentos digitalizados das pessoas"
        indexes = [models.Index(fields=["person", "kind"], name="person_document_kind_idx")]


#: Dados que só mudam com a Secretaria: identificam a pessoa ou definem regras (menoridade, contrato).
CRITICAL_FIELDS = {
    "full_name": "Nome civil",
    "social_name": "Nome social",
    "birth_date": "Nascimento",
    "cpf": "CPF",
    "rg_number": "RG",
    "rg_issuer": "Órgão emissor",
    "rg_state": "UF do RG",
    "mother_name": "Mãe",
    "father_name": "Pai",
}


class PersonChangeRequest(BaseModel):
    """Alteração de campo crítico pedida no portal, à espera da Secretaria (RF-POR-006, HU-POR-003).

    ``changes`` guarda os valores pedidos só enquanto o pedido está pendente; na decisão eles são
    apagados, e ficam os nomes dos campos (ADR-0046).
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Aguardando a Secretaria"
        APPROVED = "approved", "Aprovado"
        REJECTED = "rejected", "Recusado"
        CANCELLED = "cancelled", "Cancelado por quem pediu"

    person = models.ForeignKey(
        Person, on_delete=models.CASCADE, related_name="change_requests", db_comment="Pessoa a alterar"
    )
    requester = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="+", db_comment="Quem pediu: a própria pessoa ou o responsável"
    )
    field_names = models.JSONField(default=list, db_comment="Campos pedidos")
    changes = models.JSONField(default=dict, db_comment="Valores pedidos; esvaziado na decisão")
    document = models.ForeignKey(
        PersonDocument, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", db_comment="Comprovante"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_comment="Situação")
    decided_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que decidiu ou cancelou")
    decided_at = models.DateTimeField(null=True, blank=True, db_comment="Data da decisão")
    rejection_reason = models.CharField(max_length=500, blank=True, db_comment="Motivo da recusa, visível a quem pediu")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "person": D.PERSONAL, "requester": D.PERSONAL, "field_names": D.NON_PERSONAL, "changes": D.RESTRICTED,
        "document": D.PERSONAL, "status": D.NON_PERSONAL, "decided_by": D.NON_PERSONAL,
        "decided_at": D.NON_PERSONAL, "rejection_reason": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "people_person_change_request"
        db_table_comment = "Alterações cadastrais pedidas no portal"
        constraints = [
            models.UniqueConstraint(fields=["person"], condition=Q(status="pending"), name="person_change_one_pending")
        ]
        indexes = [models.Index(fields=["status", "created_at"], name="person_change_status_idx")]
