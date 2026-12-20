"""Cursos, matrizes curriculares, disciplinas e salas (ADR-0014; RF-CAD-013 a 015).

Turmas (``ClassGroup``), turmas-disciplina (``Section``) e atribuição docente entram no C2.2.
"""

from __future__ import annotations

from django.db import models
from django.db.models import Q

from apps.core.models.base import BaseModel, SoftDeleteModel


class EducationLevel(models.TextChoices):
    """Nível de ensino (mesmos valores de institution.EducationLevel, repetidos pela fronteira de módulo)."""

    BASIC = "basic", "Educação básica"
    HIGHER = "higher", "Educação superior"


class Program(SoftDeleteModel):
    """Curso: etapa da educação básica ou curso superior."""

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

    code = models.CharField(max_length=20, db_comment="Código do curso")
    name = models.CharField(max_length=150, db_comment="Nome do curso")
    education_level = models.CharField(max_length=10, choices=EducationLevel.choices, db_comment="Nível de ensino")
    stage = models.CharField(max_length=20, choices=Stage.choices, blank=True, db_comment="Etapa (educação básica)")
    degree_type = models.CharField(
        max_length=20, choices=DegreeType.choices, blank=True, db_comment="Grau (educação superior)"
    )
    modality = models.CharField(
        max_length=10, choices=Modality.choices, default=Modality.IN_PERSON, db_comment="Modalidade"
    )
    emec_course_code = models.CharField(max_length=20, blank=True, db_comment="Código do curso no e-MEC")
    is_active = models.BooleanField(default=True, db_comment="Curso ofertado")

    class Meta:
        db_table = "curriculum_program"
        db_table_comment = "Curso: etapa da educação básica ou curso superior"
        verbose_name = "curso"
        constraints = [
            models.UniqueConstraint(fields=["code"], condition=Q(deleted_at__isnull=True), name="program_code_uniq"),
            models.CheckConstraint(
                condition=(Q(education_level="basic") & ~Q(stage="") & Q(degree_type=""))
                | (Q(education_level="higher") & Q(stage="") & ~Q(degree_type="")),
                name="program_level_fields_consistent",
            ),
        ]


class ProgramUnit(BaseModel):
    """Unidade que oferta o curso."""

    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name="units", db_comment="Curso")
    unit = models.ForeignKey(
        "institution.Unit", on_delete=models.PROTECT, related_name="+", db_comment="Unidade que oferta"
    )

    class Meta:
        db_table = "curriculum_program_unit"
        db_table_comment = "Unidades que ofertam cada curso"
        constraints = [models.UniqueConstraint(fields=["program", "unit"], name="program_unit_uniq")]


class Curriculum(BaseModel):
    """Matriz curricular versionada de um curso."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        ACTIVE = "active", "Vigente"
        RETIRED = "retired", "Descontinuada"

    program = models.ForeignKey(Program, on_delete=models.PROTECT, related_name="curricula", db_comment="Curso")
    code = models.CharField(max_length=30, db_comment="Código da matriz")
    version = models.PositiveSmallIntegerField(db_comment="Versão (sequencial por curso)")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_comment="Situação")
    valid_from_year = models.PositiveSmallIntegerField(db_comment="Ano de início de vigência")
    total_hours = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True,
        db_comment="Carga horária total das obrigatórias (calculada na ativação)",
    )  # fmt: skip
    min_credits_per_period = models.PositiveSmallIntegerField(
        null=True, blank=True, db_comment="Mínimo de créditos por período (superior, RN-MAT-007)"
    )
    max_credits_per_period = models.PositiveSmallIntegerField(
        null=True, blank=True, db_comment="Máximo de créditos por período (superior, RN-MAT-007)"
    )
    lesson_duration_minutes = models.PositiveSmallIntegerField(default=50, db_comment="Duração da hora-aula")
    activated_at = models.DateTimeField(null=True, blank=True, db_comment="Momento da ativação")

    class Meta:
        db_table = "curriculum_curriculum"
        db_table_comment = "Matriz curricular versionada"
        verbose_name = "matriz curricular"
        constraints = [
            models.UniqueConstraint(fields=["program", "version"], name="curriculum_program_version_uniq"),
            models.CheckConstraint(
                condition=Q(max_credits_per_period__isnull=True)
                | Q(min_credits_per_period__isnull=True)
                | Q(max_credits_per_period__gte=models.F("min_credits_per_period")),
                name="curriculum_credit_range_valid",
            ),
            models.CheckConstraint(
                condition=Q(lesson_duration_minutes__gte=1), name="curriculum_lesson_duration_positive"
            ),
        ]


class CurriculumLevel(BaseModel):
    """Nível da matriz: série ou ano (básica) ou período ideal (superior)."""

    curriculum = models.ForeignKey(
        Curriculum, on_delete=models.CASCADE, related_name="levels", db_comment="Matriz curricular"
    )
    sequence = models.PositiveSmallIntegerField(db_comment="Ordem do nível")
    name = models.CharField(max_length=60, db_comment="Ex.: 5º ano; 3º período")
    reference_age = models.PositiveSmallIntegerField(
        null=True, blank=True, db_comment="Idade de referência (RN-MAT-002)"
    )

    class Meta:
        db_table = "curriculum_curriculum_level"
        db_table_comment = "Níveis (séries ou períodos) da matriz"
        ordering = ["curriculum", "sequence"]
        constraints = [models.UniqueConstraint(fields=["curriculum", "sequence"], name="curriculum_level_seq_uniq")]


class Subject(SoftDeleteModel):
    """Disciplina ou componente curricular de catálogo."""

    code = models.CharField(max_length=20, db_comment="Código da disciplina")
    name = models.CharField(max_length=150, db_comment="Nome da disciplina")
    knowledge_area = models.CharField(max_length=80, blank=True, db_comment="Área do conhecimento")
    syllabus = models.TextField(blank=True, db_comment="Ementa")
    is_active = models.BooleanField(default=True, db_comment="Disponível para novas matrizes")

    class Meta:
        db_table = "curriculum_subject"
        db_table_comment = "Catálogo de disciplinas"
        verbose_name = "disciplina"
        constraints = [
            models.UniqueConstraint(fields=["code"], condition=Q(deleted_at__isnull=True), name="subject_code_uniq")
        ]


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

    curriculum = models.ForeignKey(
        Curriculum, on_delete=models.CASCADE, related_name="components", db_comment="Matriz curricular"
    )
    level = models.ForeignKey(
        CurriculumLevel, on_delete=models.PROTECT, null=True, blank=True, related_name="components",
        db_comment="Nível; nulo = optativa sem período ideal (superior)",
    )  # fmt: skip
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="components", db_comment="Disciplina")
    workload_hours = models.DecimalField(max_digits=7, decimal_places=2, db_comment="Carga horária (horas)")
    credits = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, db_comment="Créditos")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.MANDATORY, db_comment="Tipo")
    assessment_type = models.CharField(
        max_length=12, choices=AssessmentType.choices, default=AssessmentType.NUMERIC, db_comment="Forma de avaliação"
    )
    counts_for_attendance = models.BooleanField(default=True, db_comment="Entra no cálculo de frequência")

    class Meta:
        db_table = "curriculum_curriculum_component"
        db_table_comment = "Disciplinas de cada matriz"
        constraints = [
            models.UniqueConstraint(fields=["curriculum", "subject"], name="component_curriculum_subject_uniq"),
            models.CheckConstraint(condition=Q(workload_hours__gt=0), name="component_workload_positive"),
        ]


class ComponentRequisite(BaseModel):
    """Pré-requisito ou correquisito entre componentes da mesma matriz (superior)."""

    class Kind(models.TextChoices):
        PREREQUISITE = "prerequisite", "Pré-requisito"
        COREQUISITE = "corequisite", "Correquisito"

    component = models.ForeignKey(
        CurriculumComponent, on_delete=models.CASCADE, related_name="requisites", db_comment="Componente"
    )
    required = models.ForeignKey(
        CurriculumComponent, on_delete=models.CASCADE, related_name="required_by", db_comment="Componente exigido"
    )
    kind = models.CharField(max_length=12, choices=Kind.choices, db_comment="Tipo de requisito")

    class Meta:
        db_table = "curriculum_component_requisite"
        db_table_comment = "Pré-requisitos e correquisitos"
        constraints = [
            models.UniqueConstraint(fields=["component", "required"], name="requisite_uniq"),
            models.CheckConstraint(condition=~Q(component=models.F("required")), name="requisite_not_self"),
        ]


class Room(SoftDeleteModel):
    """Sala, laboratório ou espaço físico (RF-CAD-015)."""

    class Kind(models.TextChoices):
        CLASSROOM = "classroom", "Sala de aula"
        LAB = "lab", "Laboratório"
        AUDITORIUM = "auditorium", "Auditório"
        SPORTS = "sports", "Espaço esportivo"
        OTHER = "other", "Outro"

    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, related_name="+", db_comment="Unidade")
    code = models.CharField(max_length=20, db_comment="Código da sala")
    name = models.CharField(max_length=80, db_comment="Nome da sala")
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.CLASSROOM, db_comment="Tipo")
    capacity = models.PositiveSmallIntegerField(db_comment="Capacidade (pessoas)")
    resources = models.JSONField(default=list, blank=True, db_comment='Recursos, ex.: ["projetor"]')
    is_accessible = models.BooleanField(default=False, db_comment="Acessível a pessoas com deficiência")
    is_active = models.BooleanField(default=True, db_comment="Disponível para uso")

    class Meta:
        db_table = "curriculum_room"
        db_table_comment = "Salas, laboratórios e espaços"
        verbose_name = "sala"
        constraints = [
            models.UniqueConstraint(
                fields=["unit", "code"], condition=Q(deleted_at__isnull=True), name="room_unit_code_uniq"
            ),
            models.CheckConstraint(condition=Q(capacity__gt=0), name="room_capacity_positive"),
        ]


class Shift(models.TextChoices):
    """Turno."""

    MORNING = "morning", "Manhã"
    AFTERNOON = "afternoon", "Tarde"
    EVENING = "evening", "Noite"
    FULL_DAY = "full_day", "Integral"


class ClassGroup(SoftDeleteModel):
    """Turma-base de um nível em um período (educação básica)."""

    class Status(models.TextChoices):
        PLANNED = "planned", "Planejada"
        OPEN = "open", "Aberta"
        CLOSED = "closed", "Encerrada"

    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, related_name="+", db_comment="Unidade")
    academic_period_id = models.UUIDField(db_index=True, db_comment="institution.AcademicPeriod")
    level = models.ForeignKey(
        CurriculumLevel, on_delete=models.PROTECT, related_name="class_groups", db_comment="Série ou ano da matriz"
    )
    name = models.CharField(max_length=40, db_comment="Ex.: 5º A")
    shift = models.CharField(max_length=10, choices=Shift.choices, db_comment="Turno")
    capacity = models.PositiveSmallIntegerField(db_comment="Vagas (RN-MAT-001)")
    default_room = models.ForeignKey(
        Room, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", db_comment="Sala padrão"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLANNED, db_comment="Situação")

    class Meta:
        db_table = "curriculum_class_group"
        db_table_comment = "Turmas da educação básica"
        verbose_name = "turma"
        constraints = [
            models.UniqueConstraint(
                fields=["unit", "academic_period_id", "name"],
                condition=Q(deleted_at__isnull=True),
                name="class_group_name_uniq",
            ),
            models.CheckConstraint(condition=Q(capacity__gt=0), name="class_group_capacity_positive"),
        ]


class Section(SoftDeleteModel):
    """Turma-disciplina: unidade de diário, frequência e notas (ADR-0014)."""

    class Status(models.TextChoices):
        PLANNED = "planned", "Planejada"
        OPEN = "open", "Aberta"
        CLOSED = "closed", "Encerrada"
        CANCELLED = "cancelled", "Cancelada"

    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, related_name="+", db_comment="Unidade")
    academic_period_id = models.UUIDField(db_index=True, db_comment="institution.AcademicPeriod")
    component = models.ForeignKey(
        CurriculumComponent, on_delete=models.PROTECT, related_name="sections", db_comment="Disciplina da matriz"
    )
    class_group = models.ForeignKey(
        ClassGroup, on_delete=models.PROTECT, null=True, blank=True, related_name="sections",
        db_comment="Turma (escola); nulo no superior",
    )  # fmt: skip
    code = models.CharField(max_length=30, db_comment="Ex.: 5A-MAT ou ADM101-T01")
    capacity = models.PositiveSmallIntegerField(null=True, blank=True, db_comment="Vagas; nulo = as da turma")
    shift = models.CharField(max_length=10, choices=Shift.choices, db_comment="Turno")
    room = models.ForeignKey(
        Room, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", db_comment="Sala (superior)"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLANNED, db_comment="Situação")

    class Meta:
        db_table = "curriculum_section"
        db_table_comment = "Turmas-disciplina (diário, frequência e notas)"
        verbose_name = "turma-disciplina"
        constraints = [
            models.UniqueConstraint(
                fields=["academic_period_id", "code"],
                condition=Q(deleted_at__isnull=True),
                name="section_period_code_uniq",
            ),
            models.UniqueConstraint(
                fields=["class_group", "component"],
                condition=Q(class_group__isnull=False, deleted_at__isnull=True),
                name="section_group_component_uniq",
            ),
            models.CheckConstraint(
                condition=Q(class_group__isnull=False) | Q(capacity__isnull=False), name="section_capacity_defined"
            ),
        ]
        indexes = [models.Index(fields=["unit", "academic_period_id"], name="section_unit_period_idx")]


class TeachingAssignment(BaseModel):
    """Alocação de professor em uma turma-disciplina (base do escopo do professor, RN-ACA-006)."""

    class Role(models.TextChoices):
        LEAD = "lead", "Titular"
        ASSISTANT = "assistant", "Auxiliar"
        SUBSTITUTE = "substitute", "Substituto"

    section = models.ForeignKey(
        Section, on_delete=models.CASCADE, related_name="teaching_assignments", db_comment="Turma-disciplina"
    )
    teacher_id = models.UUIDField(db_index=True, db_comment="people.Teacher")
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.LEAD, db_comment="Papel")
    valid_from = models.DateField(db_comment="Início da alocação")
    valid_until = models.DateField(null=True, blank=True, db_comment="Fim da alocação; nulo = em aberto")
    weekly_hours = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True, db_comment="Horas semanais"
    )

    class Meta:
        db_table = "curriculum_teaching_assignment"
        db_table_comment = "Professores das turmas-disciplina"
        constraints = [
            models.CheckConstraint(
                condition=Q(valid_until__isnull=True) | Q(valid_until__gte=models.F("valid_from")),
                name="teaching_assignment_interval",
            ),
        ]
