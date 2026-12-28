# Módulo `curriculum` — Estrutura acadêmica

Schema: **tenant**. Requisitos: RF-CAD-013 a 015, RN-ACA-011, RN-MAT-001, RN-MAT-007. Decisão: [ADR-0014](../../adr/0014-modelo-academico-unificado.md).

## ER

```mermaid
erDiagram
    PROGRAM ||--o{ PROGRAM_UNIT : "ofertado em"
    PROGRAM ||--o{ CURRICULUM : "versões"
    CURRICULUM ||--o{ CURRICULUM_LEVEL : "níveis"
    CURRICULUM_LEVEL ||--o{ CURRICULUM_COMPONENT : ""
    CURRICULUM ||--o{ CURRICULUM_COMPONENT : "optativas sem nível"
    SUBJECT ||--o{ CURRICULUM_COMPONENT : ""
    CURRICULUM_COMPONENT ||--o{ COMPONENT_REQUISITE : "exige"
    CURRICULUM_LEVEL ||--o{ CLASS_GROUP : ""
    CLASS_GROUP ||--o{ SECTION : "gera (escola)"
    CURRICULUM_COMPONENT ||--o{ SECTION : "ofertado como"
    ROOM ||--o{ CLASS_GROUP : "sala padrão"
    SECTION ||--o{ TEACHING_ASSIGNMENT : ""

    PROGRAM { uuid id PK
        string code UK
        string name
        string education_level
        string stage
        string degree_type
        string modality }
    CURRICULUM { uuid id PK
        uuid program_id FK
        string code
        int version
        string status
        decimal total_hours }
    CURRICULUM_LEVEL { uuid id PK
        uuid curriculum_id FK
        int sequence
        string name }
    CURRICULUM_COMPONENT { uuid id PK
        uuid curriculum_id FK
        uuid level_id FK
        uuid subject_id FK
        decimal workload_hours
        decimal credits
        string kind }
    CLASS_GROUP { uuid id PK
        uuid unit_id FK
        uuid academic_period_id
        uuid level_id FK
        string name
        string shift
        int capacity }
    SECTION { uuid id PK
        uuid unit_id FK
        uuid academic_period_id
        uuid component_id FK
        uuid class_group_id FK "nulo no superior"
        string code
        int capacity }
    TEACHING_ASSIGNMENT { uuid id PK
        uuid section_id FK
        uuid teacher_id
        string role }
```

## Justificativas

- Ver [ADR-0014](../../adr/0014-modelo-academico-unificado.md) e [visão geral](../visao-geral-er.md#2-modelo-academico-unificado).
- `Program.stage` (etapa da educação básica: infantil, fundamental anos iniciais/finais, médio) e `degree_type` (superior: bacharelado, licenciatura, tecnólogo, especialização…) são opcionais e validados conforme `education_level`.
- **Matriz versionada** (`Curriculum.version`): alunos permanecem na versão em que ingressaram; nova versão não altera históricos. Matriz `active` não pode ter componentes alterados — cria-se nova versão (service).
- `Subject` é catálogo reutilizável entre matrizes (equivalências no R2 se apoiam nele).
- `Section.capacity` nula herda a capacidade da turma (escola). Vagas (RN-MAT-001) são verificadas no service com bloqueio de linha da turma/seção.
- `academic_period_id` **não** é FK física: a exceção do ADR-0006 vale apenas para `Unit`. O período é referenciado por UUID e validado via `institution.interfaces`.
- `TeachingAssignment.teacher_id` referencia `people.Teacher` por UUID (fronteira de módulo). É a base do escopo ABAC do professor (RN-ACA-006).
- Grade de horários e detecção de conflitos (RN-ACA-011) ficam no app [`scheduling`](scheduling.md) (C10.4), que referencia `Section` e `Room` por UUID e lê o professor de `TeachingAssignment`.

## Desvios no C2.2

- `Section.room` (FK opcional para `Room`): a oferta do superior não tem turma-base e precisa da própria sala. Na escola, vale a `default_room` da turma.
- `ClassGroup.status` e `Section.status` (planejada, aberta, encerrada; a seção também pode ser cancelada). Na escola, a situação das turmas-disciplina acompanha a turma; individualmente, só o cancelamento.
- Capacidade da turma ou oferta acima da capacidade da sala é bloqueada (`capacity_exceeds_room`): **A VALIDAR**.
- `TeachingAssignment` sem `valid_from` assume o início do período; as datas ficam dentro do período letivo. Um titular por intervalo; o mesmo professor não se sobrepõe na mesma turma-disciplina.

## Desvios no C2.1

- `Subject.is_active`: disciplina usada em matriz não é excluída, só desativada.
- `Curriculum.activated_at` e as restrições `curriculum_lesson_duration_positive` e `room_capacity_positive`.
- `Program.Modality`, `Room` e os demais models seguem o desenho abaixo. `ClassGroup`, `Section` e `TeachingAssignment` entram no C2.2.

## Código

```python
# apps/curriculum/models.py
"""Programas, matrizes, componentes, salas, turmas e turmas-disciplina."""
from __future__ import annotations

from django.db import models
from django.db.models import Q

from apps.core.models.base import BaseModel, SoftDeleteModel


class EducationLevel(models.TextChoices):
    """Nível de ensino (mesmos valores de institution.EducationLevel, duplicados por fronteira de módulo)."""

    BASIC = "basic", "Educação básica"
    HIGHER = "higher", "Educação superior"


class Shift(models.TextChoices):
    """Turno."""

    MORNING = "morning", "Manhã"
    AFTERNOON = "afternoon", "Tarde"
    EVENING = "evening", "Noite"
    FULL_DAY = "full_day", "Integral"


class Program(SoftDeleteModel):
    """Programa: etapa da educação básica ou curso superior."""

    class Stage(models.TextChoices):
        EARLY_CHILDHOOD = "early_childhood", "Educação Infantil"
        ELEMENTARY_EARLY = "elementary_early", "Ensino Fundamental — Anos Iniciais"
        ELEMENTARY_LATE = "elementary_late", "Ensino Fundamental — Anos Finais"
        HIGH_SCHOOL = "high_school", "Ensino Médio"

    class DegreeType(models.TextChoices):
        BACHELOR = "bachelor", "Bacharelado"
        LICENTIATE = "licentiate", "Licenciatura"
        TECHNOLOGIST = "technologist", "Tecnólogo"
        SPECIALIZATION = "specialization", "Especialização (lato sensu)"
        MASTER = "master", "Mestrado"
        DOCTORATE = "doctorate", "Doutorado"
        EXTENSION = "extension", "Extensão"

    class Modality(models.TextChoices):
        IN_PERSON = "in_person", "Presencial"
        DISTANCE = "distance", "A distância"
        HYBRID = "hybrid", "Híbrido"

    code = models.CharField(max_length=20)
    name = models.CharField(max_length=150)
    education_level = models.CharField(max_length=10, choices=EducationLevel.choices)
    stage = models.CharField(max_length=20, choices=Stage.choices, blank=True)
    degree_type = models.CharField(max_length=20, choices=DegreeType.choices, blank=True)
    modality = models.CharField(max_length=10, choices=Modality.choices, default=Modality.IN_PERSON)
    emec_course_code = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "curriculum_program"
        verbose_name = "programa"
        constraints = [
            models.UniqueConstraint(fields=["code"], condition=Q(deleted_at__isnull=True), name="program_code_uniq"),
            models.CheckConstraint(
                condition=(Q(education_level="basic") & ~Q(stage="") & Q(degree_type=""))
                | (Q(education_level="higher") & Q(stage="") & ~Q(degree_type="")),
                name="program_level_fields_consistent",
            ),
        ]


class ProgramUnit(BaseModel):
    """Unidade que oferta o programa."""

    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name="units")
    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = "curriculum_program_unit"
        constraints = [models.UniqueConstraint(fields=["program", "unit"], name="program_unit_uniq")]


class Curriculum(BaseModel):
    """Matriz curricular versionada de um programa."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        ACTIVE = "active", "Vigente"
        RETIRED = "retired", "Descontinuada"

    program = models.ForeignKey(Program, on_delete=models.PROTECT, related_name="curricula")
    code = models.CharField(max_length=30)
    version = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    valid_from_year = models.PositiveSmallIntegerField()
    total_hours = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    min_credits_per_period = models.PositiveSmallIntegerField(null=True, blank=True, db_comment="Superior (RN-MAT-007)")
    max_credits_per_period = models.PositiveSmallIntegerField(null=True, blank=True, db_comment="Superior (RN-MAT-007)")
    lesson_duration_minutes = models.PositiveSmallIntegerField(default=50, db_comment="Duração da hora-aula")

    class Meta:
        db_table = "curriculum_curriculum"
        verbose_name = "matriz curricular"
        constraints = [
            models.UniqueConstraint(fields=["program", "version"], name="curriculum_program_version_uniq"),
            models.CheckConstraint(
                condition=Q(max_credits_per_period__isnull=True) | Q(min_credits_per_period__isnull=True)
                | Q(max_credits_per_period__gte=models.F("min_credits_per_period")),
                name="curriculum_credit_range_valid",
            ),
        ]


class CurriculumLevel(BaseModel):
    """Nível da matriz: série/ano (básica) ou período ideal (superior)."""

    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name="levels")
    sequence = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=60, db_comment="Ex.: 5º ano; 3º período")
    reference_age = models.PositiveSmallIntegerField(null=True, blank=True, db_comment="Idade de referência (RN-MAT-002)")

    class Meta:
        db_table = "curriculum_curriculum_level"
        ordering = ["curriculum", "sequence"]
        constraints = [models.UniqueConstraint(fields=["curriculum", "sequence"], name="curriculum_level_seq_uniq")]


class Subject(SoftDeleteModel):
    """Disciplina ou componente curricular de catálogo."""

    code = models.CharField(max_length=20)
    name = models.CharField(max_length=150)
    knowledge_area = models.CharField(max_length=80, blank=True, db_comment="Área do conhecimento")
    syllabus = models.TextField(blank=True, db_comment="Ementa")

    class Meta:
        db_table = "curriculum_subject"
        verbose_name = "disciplina"
        constraints = [models.UniqueConstraint(fields=["code"], condition=Q(deleted_at__isnull=True), name="subject_code_uniq")]


class CurriculumComponent(BaseModel):
    """Disciplina dentro de uma matriz, com carga, créditos e tipo."""

    class Kind(models.TextChoices):
        MANDATORY = "mandatory", "Obrigatória"
        ELECTIVE = "elective", "Eletiva"
        OPTIONAL = "optional", "Optativa"

    class AssessmentType(models.TextChoices):
        NUMERIC = "numeric", "Nota numérica"
        CONCEPT = "concept", "Conceito"
        DESCRIPTIVE = "descriptive", "Parecer descritivo"
        NONE = "none", "Sem avaliação"

    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name="components")
    level = models.ForeignKey(CurriculumLevel, on_delete=models.PROTECT, null=True, blank=True,
                              related_name="components", db_comment="Nulo = optativa sem período ideal (superior)")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="components")
    workload_hours = models.DecimalField(max_digits=7, decimal_places=2)
    credits = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.MANDATORY)
    assessment_type = models.CharField(max_length=12, choices=AssessmentType.choices, default=AssessmentType.NUMERIC)
    counts_for_attendance = models.BooleanField(default=True)

    class Meta:
        db_table = "curriculum_curriculum_component"
        constraints = [
            models.UniqueConstraint(fields=["curriculum", "subject"], name="component_curriculum_subject_uniq"),
            models.CheckConstraint(condition=Q(workload_hours__gt=0), name="component_workload_positive"),
        ]


class ComponentRequisite(BaseModel):
    """Pré-requisito ou correquisito entre componentes da mesma matriz (superior)."""

    class Kind(models.TextChoices):
        PREREQUISITE = "prerequisite", "Pré-requisito"
        COREQUISITE = "corequisite", "Correquisito"

    component = models.ForeignKey(CurriculumComponent, on_delete=models.CASCADE, related_name="requisites")
    required = models.ForeignKey(CurriculumComponent, on_delete=models.CASCADE, related_name="required_by")
    kind = models.CharField(max_length=12, choices=Kind.choices)

    class Meta:
        db_table = "curriculum_component_requisite"
        constraints = [
            models.UniqueConstraint(fields=["component", "required"], name="requisite_uniq"),
            models.CheckConstraint(condition=~Q(component=models.F("required")), name="requisite_not_self"),
        ]


class Room(SoftDeleteModel):
    """Sala, laboratório ou espaço físico."""

    class Kind(models.TextChoices):
        CLASSROOM = "classroom", "Sala de aula"
        LAB = "lab", "Laboratório"
        AUDITORIUM = "auditorium", "Auditório"
        SPORTS = "sports", "Espaço esportivo"
        OTHER = "other", "Outro"

    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, related_name="+")
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.CLASSROOM)
    capacity = models.PositiveSmallIntegerField()
    resources = models.JSONField(default=list, blank=True, db_comment="Ex.: [\"projetor\", \"acessível\"]")
    is_accessible = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "curriculum_room"
        constraints = [models.UniqueConstraint(fields=["unit", "code"], condition=Q(deleted_at__isnull=True),
                                               name="room_unit_code_uniq")]


class ClassGroup(SoftDeleteModel):
    """Turma-base de um nível em um período (obrigatória na escola)."""

    class Status(models.TextChoices):
        PLANNED = "planned", "Planejada"
        OPEN = "open", "Aberta"
        CLOSED = "closed", "Encerrada"

    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, related_name="+")
    academic_period_id = models.UUIDField(db_index=True, db_comment="institution.AcademicPeriod")
    level = models.ForeignKey(CurriculumLevel, on_delete=models.PROTECT, related_name="class_groups")
    name = models.CharField(max_length=40, db_comment="Ex.: 5º A")
    shift = models.CharField(max_length=10, choices=Shift.choices)
    capacity = models.PositiveSmallIntegerField()
    default_room = models.ForeignKey(Room, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLANNED)

    class Meta:
        db_table = "curriculum_class_group"
        verbose_name = "turma"
        constraints = [
            models.UniqueConstraint(fields=["unit", "academic_period_id", "name"], condition=Q(deleted_at__isnull=True),
                                    name="class_group_name_uniq"),
            models.CheckConstraint(condition=Q(capacity__gt=0), name="class_group_capacity_positive"),
        ]


class Section(SoftDeleteModel):
    """Turma-disciplina: unidade de diário, frequência e notas (ADR-0014)."""

    class Status(models.TextChoices):
        PLANNED = "planned", "Planejada"
        OPEN = "open", "Aberta"
        CLOSED = "closed", "Encerrada"
        CANCELLED = "cancelled", "Cancelada"

    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, related_name="+")
    academic_period_id = models.UUIDField(db_index=True)
    component = models.ForeignKey(CurriculumComponent, on_delete=models.PROTECT, related_name="sections")
    class_group = models.ForeignKey(ClassGroup, on_delete=models.PROTECT, null=True, blank=True, related_name="sections")
    code = models.CharField(max_length=30, db_comment="Ex.: 5A-MAT ou ADM101-T01")
    capacity = models.PositiveSmallIntegerField(null=True, blank=True, db_comment="Nulo = capacidade da turma")
    shift = models.CharField(max_length=10, choices=Shift.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLANNED)

    class Meta:
        db_table = "curriculum_section"
        verbose_name = "turma-disciplina"
        constraints = [
            models.UniqueConstraint(fields=["academic_period_id", "code"], condition=Q(deleted_at__isnull=True),
                                    name="section_period_code_uniq"),
            models.UniqueConstraint(fields=["class_group", "component"],
                                    condition=Q(class_group__isnull=False, deleted_at__isnull=True),
                                    name="section_group_component_uniq"),
            models.CheckConstraint(condition=Q(class_group__isnull=False) | Q(capacity__isnull=False),
                                   name="section_capacity_defined"),
        ]
        indexes = [models.Index(fields=["unit", "academic_period_id"], name="section_unit_period_idx")]


class TeachingAssignment(BaseModel):
    """Alocação de professor em uma turma-disciplina."""

    class Role(models.TextChoices):
        LEAD = "lead", "Titular"
        ASSISTANT = "assistant", "Auxiliar"
        SUBSTITUTE = "substitute", "Substituto"

    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="teaching_assignments")
    teacher_id = models.UUIDField(db_index=True, db_comment="people.Teacher")
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.LEAD)
    valid_from = models.DateField()
    valid_until = models.DateField(null=True, blank=True)
    weekly_hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    class Meta:
        db_table = "curriculum_teaching_assignment"
        constraints = [
            models.CheckConstraint(condition=Q(valid_until__isnull=True) | Q(valid_until__gte=models.F("valid_from")),
                                   name="teaching_assignment_interval"),
        ]
```

Nota de fronteira: `curriculum` referencia `people.Teacher` e `institution.AcademicPeriod` por UUID; `ClassGroup`/`Section` dependem de `Unit` por FK (exceção ADR-0006).
