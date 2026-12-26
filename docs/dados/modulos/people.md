# Módulo `people` — Cadastro de pessoas

Schema: **tenant**. Requisitos: RF-CAD-001 a 011, RF-CAD-016, RN-CAD-001 a 008, RN-LGPD-004. Classificação dos campos: [classificacao-dados-pessoais.md §5](../classificacao-dados-pessoais.md#5-campos-pessoais-do-ciclo-1).

## ER

```mermaid
erDiagram
    PERSON ||--o{ PERSON_CONTACT : ""
    PERSON ||--o{ ADDRESS : ""
    PERSON ||--o| STUDENT : "papel"
    PERSON ||--o| TEACHER : "papel"
    PERSON ||--o| STAFF : "papel"
    TEACHER ||--o{ TEACHER_QUALIFICATION : ""
    STUDENT ||--o{ GUARDIANSHIP_LINK : "tem responsáveis"
    PERSON ||--o{ GUARDIANSHIP_LINK : "é responsável"
    PERSON ||--o| HEALTH_RECORD : ""
    PERSON ||--o{ EMERGENCY_CONTACT : ""
    PERSON ||--o{ SPECIAL_NEED : ""
    STUDENT ||--o{ PEDAGOGICAL_ACCOMMODATION : ""
    STUDENT ||--o{ AUTHORIZED_PICKUP : ""
    PERSON ||--o{ PERSON_DOCUMENT : ""
    PERSON ||--o{ PERSON_CHANGE_REQUEST : "alteração pedida"
    PERSON_CHANGE_REQUEST }o--o| PERSON_DOCUMENT : "comprovante"
    USER ||--o| PERSON : "acessa como"

    PERSON { uuid id PK
        string full_name
        string social_name
        date birth_date
        string cpf
        string race_color
        uuid user_id FK
        timestamptz anonymized_at }
    STUDENT { uuid id PK
        uuid person_id FK
        string registration_number UK
        uuid unit_id FK
        string status }
    GUARDIANSHIP_LINK { uuid id PK
        uuid student_id FK
        uuid guardian_id FK
        string relationship
        bool is_legal_guardian
        bool is_pedagogical
        bool is_financial
        bool access_restricted }
    SPECIAL_NEED { uuid id PK
        uuid person_id FK
        string category
        text diagnosis_description "cifrado"
        text cid_code "cifrado" }
    PEDAGOGICAL_ACCOMMODATION { uuid id PK
        uuid student_id FK
        text description
        bool is_active }
    PERSON_CHANGE_REQUEST { uuid id PK
        uuid person_id FK
        uuid requester_id FK
        json field_names
        json changes "esvaziado na decisão"
        string status }
```

> **Implementação (C1C.2):** os desvios deste modelo estão em [modulos/pessoas.md §4](../../modulos/pessoas.md#4-desvios-do-modelo-de-dados): índice trigram condicional, campos de saúde cifrados, `PersonDocument` no C1C.3 e zona com opções.
>
> **C8.1:** `PersonChangeRequest` guarda a alteração de campo crítico pedida no portal, com um pedido pendente por pessoa (constraint parcial) e os valores apagados na decisão ([ADR-0046](../../adr/0046-meus-dados-direto-e-campos-criticos-com-aprovacao.md)). O código está em `apps/people/models.py`.

## Justificativas

- **Cadastro único de pessoa** com papéis 1:1 (`Student`, `Teacher`, `Staff`) e vínculo `GuardianshipLink` para responsáveis (RN-CAD-008): uma mãe professora é uma só `Person`. Responsável não tem tabela própria; é a `Person` do lado `guardian` do vínculo.
- **CPF único por tenant** com constraint parcial (ignorando nulos e excluídos) — RN-CAD-001. Busca por nome com índice trigram sobre `full_name` normalizado.
- `race_color` é **SENSITIVE**; coletado por exigência censitária, com opção “não declarada”. Base legal **A VALIDAR**.
- **Saúde e necessidades especiais em tabelas separadas** de `Person`: permitem permissão, auditoria de leitura e expurgo independentes (RN-CAD-006). Diagnóstico e CID cifrados ([ADR-0013](../../adr/0013-criptografia-campos-sensiveis.md)).
- `PedagogicalAccommodation` separa **o que o professor precisa saber** (adaptação) do diagnóstico (perfis.md, nota 3).
- `GuardianshipLink`: papéis independentes (legal, pedagógico, financeiro padrão); restrição de acesso por decisão judicial com documento (RN-CAD-005). O responsável financeiro **da matrícula** é definido em `enrollment` (RN-CAD-004); aqui fica o padrão sugerido.
- Regra “menor exige responsável legal” (RN-CAD-003) depende da data de nascimento e é aplicada no service (cadastro fica `is_complete=False`); não é expressável como constraint.
- **Anonimização** (RN-LGPD-004): `anonymized_at` + substituição de campos; vínculos acadêmicos e financeiros permanecem pelo `id`.
- Categorias de necessidades especiais seguem lista inicial compatível com o Censo Escolar — lista final **A VALIDAR (AV-07)**.

## Código

```python
# apps/people/models.py
"""Pessoas e seus papéis: aluno, responsável, professor, funcionário."""
from __future__ import annotations

from typing import ClassVar

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex, OpClass
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from apps.core.data_classification import DataClass as D
from apps.core.fields import EncryptedTextField
from apps.core.models.base import BaseModel, SoftDeleteModel
from apps.core.validators import validate_cpf

TECH = {f: D.NON_PERSONAL for f in ("id", "created_at", "updated_at", "created_by", "updated_by", "deleted_at", "deleted_by")}


class Person(SoftDeleteModel):
    """Pessoa natural cadastrada no tenant (cadastro único — RF-CAD-001)."""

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
    birth_date = models.DateField(null=True, blank=True)
    sex = models.CharField(max_length=15, choices=Sex.choices, default=Sex.NOT_INFORMED)
    race_color = models.CharField(max_length=15, choices=RaceColor.choices, default=RaceColor.NOT_DECLARED)
    nationality = models.CharField(max_length=2, default="BR", db_comment="ISO 3166-1 alfa-2")
    birth_city_ibge = models.CharField(max_length=7, blank=True)
    birth_state = models.CharField(max_length=2, blank=True)
    cpf = models.CharField(max_length=11, null=True, blank=True, validators=[validate_cpf])
    rg_number = models.CharField(max_length=20, blank=True)
    rg_issuer = models.CharField(max_length=20, blank=True)
    rg_state = models.CharField(max_length=2, blank=True)
    mother_name = models.CharField(max_length=200, blank=True)
    father_name = models.CharField(max_length=200, blank=True)
    email = models.CharField(max_length=254, blank=True)
    photo_document_id = models.UUIDField(null=True, blank=True, db_comment="documents.Document da foto")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
                                related_name="+", db_comment="Identidade global vinculada (ADR-0004)")
    anonymized_at = models.DateTimeField(null=True, blank=True, db_comment="RN-LGPD-004")

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        "full_name": D.PERSONAL, "social_name": D.PERSONAL, "birth_date": D.PERSONAL, "sex": D.PERSONAL,
        "race_color": D.SENSITIVE, "nationality": D.PERSONAL, "birth_city_ibge": D.PERSONAL, "birth_state": D.PERSONAL,
        "cpf": D.RESTRICTED, "rg_number": D.RESTRICTED, "rg_issuer": D.RESTRICTED, "rg_state": D.RESTRICTED,
        "mother_name": D.RESTRICTED, "father_name": D.RESTRICTED, "email": D.PERSONAL,
        "photo_document_id": D.PERSONAL, "user": D.PERSONAL, "anonymized_at": D.NON_PERSONAL,
    }

    class Meta:
        db_table = "people_person"
        verbose_name = "pessoa"
        constraints = [
            models.UniqueConstraint(fields=["cpf"], condition=Q(cpf__isnull=False, deleted_at__isnull=True),
                                    name="person_cpf_uniq"),
        ]
        indexes = [
            GinIndex(OpClass(Lower("full_name"), name="gin_trgm_ops"), name="person_name_trgm_idx"),
            models.Index(fields=["birth_date"], name="person_birth_date_idx"),
        ]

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

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="contacts")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    value = models.CharField(max_length=254)
    is_primary = models.BooleanField(default=False)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {"person": D.PERSONAL, "kind": D.NON_PERSONAL,
                                                     "value": D.PERSONAL, "is_primary": D.NON_PERSONAL}

    class Meta:
        db_table = "people_person_contact"
        constraints = [models.UniqueConstraint(fields=["person", "kind"], condition=Q(is_primary=True),
                                               name="contact_one_primary_per_kind")]


class Address(BaseModel):
    """Endereço da pessoa."""

    class Kind(models.TextChoices):
        RESIDENTIAL = "residential", "Residencial"
        COMMERCIAL = "commercial", "Comercial"
        BILLING = "billing", "Cobrança"

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="addresses")
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.RESIDENTIAL)
    postal_code = models.CharField(max_length=8)
    street = models.CharField(max_length=150)
    number = models.CharField(max_length=20)
    complement = models.CharField(max_length=80, blank=True)
    district = models.CharField(max_length=80)
    city_ibge_code = models.CharField(max_length=7)
    city_name = models.CharField(max_length=80)
    state = models.CharField(max_length=2)
    zone = models.CharField(max_length=10, blank=True, db_comment="urbana/rural (censo)")
    is_primary = models.BooleanField(default=False)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        f: D.RESTRICTED for f in ("person", "kind", "postal_code", "street", "number", "complement", "district",
                                   "city_ibge_code", "city_name", "state", "zone", "is_primary")
    }

    class Meta:
        db_table = "people_address"
        constraints = [models.UniqueConstraint(fields=["person"], condition=Q(is_primary=True), name="address_one_primary")]


class Student(SoftDeleteModel):
    """Papel de aluno de uma pessoa."""

    class Status(models.TextChoices):
        PROSPECT = "prospect", "Candidato"
        ACTIVE = "active", "Ativo"
        INACTIVE = "inactive", "Inativo"
        GRADUATED = "graduated", "Concluinte"
        TRANSFERRED = "transferred", "Transferido"

    person = models.OneToOneField(Person, on_delete=models.PROTECT, related_name="student")
    registration_number = models.CharField(max_length=30, db_comment="RA")
    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, related_name="+",
                             db_comment="Unidade de vínculo principal")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PROSPECT)
    is_complete = models.BooleanField(default=False, db_comment="Cadastro completo (inclui responsável legal se menor)")
    previous_school = models.CharField(max_length=200, blank=True)
    inep_student_code = models.CharField(max_length=12, blank=True, db_comment="ID do aluno no Educacenso")

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        "person": D.PERSONAL, "registration_number": D.PERSONAL, "unit": D.PERSONAL, "status": D.PERSONAL,
        "is_complete": D.NON_PERSONAL, "previous_school": D.PERSONAL, "inep_student_code": D.PERSONAL,
    }

    class Meta:
        db_table = "people_student"
        verbose_name = "aluno"
        constraints = [models.UniqueConstraint(fields=["registration_number"], condition=Q(deleted_at__isnull=True),
                                               name="student_registration_uniq")]
        indexes = [models.Index(fields=["unit", "status"], name="student_unit_status_idx")]


class GuardianshipLink(SoftDeleteModel):
    """Vínculo entre aluno e responsável, com papéis e restrições (RF-CAD-004)."""

    class Relationship(models.TextChoices):
        MOTHER = "mother", "Mãe"
        FATHER = "father", "Pai"
        LEGAL_GUARDIAN = "legal_guardian", "Tutor(a) legal"
        GRANDPARENT = "grandparent", "Avó/Avô"
        SIBLING = "sibling", "Irmã(o)"
        STEPPARENT = "stepparent", "Madrasta/Padrasto"
        SELF = "self", "O próprio aluno"
        OTHER = "other", "Outro"

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="guardianships")
    guardian = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="guardianships")
    relationship = models.CharField(max_length=20, choices=Relationship.choices)
    is_legal_guardian = models.BooleanField(default=False)
    is_pedagogical = models.BooleanField(default=True)
    is_financial = models.BooleanField(default=False, db_comment="Responsável financeiro padrão sugerido na matrícula")
    lives_with_student = models.BooleanField(default=False)
    access_restricted = models.BooleanField(default=False, db_comment="RN-CAD-005")
    restriction_reason = models.TextField(blank=True)
    restriction_document_id = models.UUIDField(null=True, blank=True)
    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        "student": D.PERSONAL, "guardian": D.PERSONAL, "relationship": D.PERSONAL,
        "is_legal_guardian": D.PERSONAL, "is_pedagogical": D.PERSONAL, "is_financial": D.PERSONAL,
        "lives_with_student": D.PERSONAL, "access_restricted": D.RESTRICTED, "restriction_reason": D.RESTRICTED,
        "restriction_document_id": D.RESTRICTED, "valid_from": D.PERSONAL, "valid_until": D.PERSONAL,
    }

    class Meta:
        db_table = "people_guardianship_link"
        constraints = [
            models.UniqueConstraint(fields=["student", "guardian"], condition=Q(deleted_at__isnull=True),
                                    name="guardianship_uniq"),
            models.CheckConstraint(condition=~Q(access_restricted=True) | Q(restriction_document_id__isnull=False),
                                   name="guardianship_restriction_requires_document"),
        ]
        indexes = [models.Index(fields=["guardian"], name="guardianship_guardian_idx")]


class Teacher(SoftDeleteModel):
    """Papel de professor."""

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

    person = models.OneToOneField(Person, on_delete=models.PROTECT, related_name="teacher")
    highest_degree = models.CharField(max_length=12, choices=Degree.choices)
    regime = models.CharField(max_length=10, choices=Regime.choices)
    contracted_weekly_hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    lattes_url = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        "person": D.PERSONAL, "highest_degree": D.PERSONAL, "regime": D.PERSONAL,
        "contracted_weekly_hours": D.PERSONAL, "lattes_url": D.PERSONAL, "is_active": D.NON_PERSONAL,
    }

    class Meta:
        db_table = "people_teacher"
        verbose_name = "professor"


class TeacherQualification(BaseModel):
    """Formação acadêmica do professor."""

    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name="qualifications")
    degree = models.CharField(max_length=12, choices=Teacher.Degree.choices)
    course_name = models.CharField(max_length=150)
    institution_name = models.CharField(max_length=150)
    completion_year = models.PositiveSmallIntegerField(null=True, blank=True)
    certificate_document_id = models.UUIDField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        f: D.PERSONAL for f in ("teacher", "degree", "course_name", "institution_name", "completion_year",
                                 "certificate_document_id")
    }

    class Meta:
        db_table = "people_teacher_qualification"


class Staff(SoftDeleteModel):
    """Papel de funcionário."""

    person = models.OneToOneField(Person, on_delete=models.PROTECT, related_name="staff")
    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, related_name="+")
    job_title = models.CharField(max_length=100)
    department = models.CharField(max_length=100, blank=True)
    hired_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        "person": D.PERSONAL, "unit": D.PERSONAL, "job_title": D.PERSONAL, "department": D.PERSONAL,
        "hired_on": D.PERSONAL, "is_active": D.NON_PERSONAL,
    }

    class Meta:
        db_table = "people_staff"
        verbose_name = "funcionário"


class HealthRecord(BaseModel):
    """Ficha de saúde (dado sensível — RN-CAD-006)."""

    person = models.OneToOneField(Person, on_delete=models.CASCADE, related_name="health_record")
    blood_type = models.CharField(max_length=3, blank=True)
    allergies = models.TextField(blank=True)
    continuous_medications = models.TextField(blank=True)
    dietary_restrictions = models.TextField(blank=True)
    health_plan_name = models.CharField(max_length=100, blank=True)
    health_plan_number = models.CharField(max_length=40, blank=True)
    clinical_notes = EncryptedTextField(blank=True, db_comment="Observações clínicas, cifradas")

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        f: D.SENSITIVE for f in ("person", "blood_type", "allergies", "continuous_medications",
                                  "dietary_restrictions", "health_plan_name", "health_plan_number", "clinical_notes")
    }

    class Meta:
        db_table = "people_health_record"


class EmergencyContact(BaseModel):
    """Contato para emergências."""

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="emergency_contacts")
    name = models.CharField(max_length=150)
    relationship = models.CharField(max_length=60)
    phone = models.CharField(max_length=20)
    priority = models.PositiveSmallIntegerField(default=1)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {f: D.PERSONAL for f in ("person", "name", "relationship", "phone", "priority")}

    class Meta:
        db_table = "people_emergency_contact"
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

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="special_needs")
    category = models.CharField(max_length=15, choices=Category.choices)
    diagnosis_description = EncryptedTextField(blank=True)
    cid_code = EncryptedTextField(blank=True)
    has_medical_report = models.BooleanField(default=False)
    report_document_id = models.UUIDField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        f: D.SENSITIVE for f in ("person", "category", "diagnosis_description", "cid_code",
                                  "has_medical_report", "report_document_id")
    }

    class Meta:
        db_table = "people_special_need"


class PedagogicalAccommodation(BaseModel):
    """Adaptação pedagógica visível ao professor, redigida sem diagnóstico."""

    class AppliesTo(models.TextChoices):
        ASSESSMENT = "assessment", "Avaliações"
        CLASSROOM = "classroom", "Sala de aula"
        BOTH = "both", "Ambos"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="accommodations")
    description = models.TextField()
    applies_to = models.CharField(max_length=12, choices=AppliesTo.choices, default=AppliesTo.BOTH)
    is_active = models.BooleanField(default=True)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        "student": D.SENSITIVE, "description": D.SENSITIVE, "applies_to": D.SENSITIVE, "is_active": D.NON_PERSONAL,
    }

    class Meta:
        db_table = "people_pedagogical_accommodation"


class AuthorizedPickup(BaseModel):
    """Pessoa autorizada a buscar o aluno (educação básica — RF-CAD-008)."""

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="authorized_pickups")
    name = models.CharField(max_length=150)
    document_number = models.CharField(max_length=30)
    relationship = models.CharField(max_length=60)
    photo_document_id = models.UUIDField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        f: D.RESTRICTED for f in ("student", "name", "document_number", "relationship", "photo_document_id", "valid_until")
    }

    class Meta:
        db_table = "people_authorized_pickup"


class PersonDocument(BaseModel):
    """Documento digitalizado da pessoa, com conferência pela secretaria (RF-CAD-011)."""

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

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    number = models.CharField(max_length=40, blank=True)
    document_id = models.UUIDField(db_comment="documents.Document (arquivo versionado)")
    issued_on = models.DateField(null=True, blank=True)
    expires_on = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    verified_by = models.UUIDField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, D]] = TECH | {
        "person": D.PERSONAL, "kind": D.PERSONAL, "number": D.RESTRICTED, "document_id": D.PERSONAL,
        "issued_on": D.PERSONAL, "expires_on": D.PERSONAL, "status": D.NON_PERSONAL,
        "verified_by": D.NON_PERSONAL, "verified_at": D.NON_PERSONAL,
    }

    class Meta:
        db_table = "people_person_document"
        indexes = [models.Index(fields=["person", "kind"], name="person_document_kind_idx")]
```

Observações:

- O índice trigram exige `pg_trgm`; a busca sem acento usa uma função `immutable_unaccent` criada na migração do `core` e aplicada no selector (o índice será ajustado para `immutable_unaccent(lower(full_name))` na Parte B).
- `PersonDocument` com `kind=medical_report` tem leitura auditada como `SENSITIVE` pelo serviço `documents`, independentemente da classe declarada do campo.
- A rotina diária de maioridade (RN-CAD-003) consulta `birth_date` e publica `StudentReachedMajority`.
