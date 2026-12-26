"""Dados pessoais do cadastro: relatório do titular e eliminação (ADR-0044)."""

from __future__ import annotations

import uuid

from django.db.models import Q

from apps.core.personal_data import DataSubject, Erased, PersonalDataSource, Section, pairs, table
from apps.people import services
from apps.people.models import CRITICAL_FIELDS, GuardianshipLink, HealthRecord, Person, Staff, Student, Teacher


def data_subject(person_id: uuid.UUID) -> DataSubject | None:
    """Titular pelo cadastro; ``None`` se não existe ou já foi anonimizado."""
    person = Person.objects.filter(id=person_id, anonymized_at__isnull=True).first()
    if person is None:
        return None
    student_id = Student.objects.filter(person=person).values_list("id", flat=True).first()
    return DataSubject(person_id=person.id, student_id=student_id, user_id=person.user_id, cpf=person.cpf or "")


def _name(person: Person) -> str:
    return str(person.display_name)


class PeopleData(PersonalDataSource):
    name = "people"
    order = 10

    def collect(self, subject: DataSubject) -> list[Section]:
        p = Person.objects.get(id=subject.person_id)
        sections = [
            pairs(
                "Identificação",
                [
                    ("Nome civil", p.full_name), ("Nome social", p.social_name), ("Nascimento", p.birth_date),
                    ("Sexo", p.get_sex_display()), ("Cor ou raça", p.get_race_color_display()),
                    ("Nacionalidade", p.nationality), ("Município de nascimento (IBGE)", p.birth_city_ibge),
                    ("UF de nascimento", p.birth_state), ("CPF", p.cpf), ("RG", p.rg_number),
                    ("Órgão emissor", p.rg_issuer), ("UF do RG", p.rg_state), ("Mãe", p.mother_name),
                    ("Pai", p.father_name), ("E-mail", p.email), ("Foto no cadastro", bool(p.photo_document_id)),
                    ("Cadastrado em", p.created_at),
                ],
            ),
            table(
                "Contatos", ["Tipo", "Contato", "Principal"],
                [(c.get_kind_display(), c.value, c.is_primary) for c in p.contacts.order_by("kind", "created_at")],
            ),
            table(
                "Endereços", ["Tipo", "Endereço", "Bairro", "Município", "UF", "CEP"],
                [
                    (a.get_kind_display(), f"{a.street}, {a.number} {a.complement}".strip(), a.district,
                     a.city_name, a.state, a.postal_code)
                    for a in p.addresses.order_by("-is_primary", "created_at")
                ],
            ),
            table(
                "Contatos de emergência", ["Nome", "Relação", "Telefone"],
                [(c.name, c.relationship, c.phone) for c in p.emergency_contacts.order_by("priority")],
            ),
            table(
                "Alterações pedidas no portal", ["Pedido em", "Dados", "Situação", "Decidido em"],
                [
                    (r.created_at, ", ".join(CRITICAL_FIELDS.get(f, f) for f in r.field_names),
                     r.get_status_display(), r.decided_at)
                    for r in p.change_requests.order_by("created_at")
                ],
            ),
        ]  # fmt: skip
        sections += self._health(p)
        sections += self._roles(p)
        sections.append(
            table(
                "Documentos digitalizados", ["Tipo", "Número", "Emissão", "Validade", "Situação", "Enviado em"],
                [
                    (d.get_kind_display(), d.number, d.issued_on, d.expires_on, d.get_status_display(), d.created_at)
                    for d in p.documents.order_by("created_at")
                    # A existência de decisão judicial é tratada em ``review_notes``.
                    if d.kind != "court_order"
                ],
            )
        )  # fmt: skip
        return sections

    def _health(self, p: Person) -> list[Section]:
        h = HealthRecord.objects.filter(person=p).first()
        sections = []
        if h is not None:
            sections.append(
                pairs(
                    "Saúde",
                    [
                        ("Tipo sanguíneo", h.blood_type), ("Alergias", h.allergies),
                        ("Medicamentos de uso contínuo", h.continuous_medications),
                        ("Restrições alimentares", h.dietary_restrictions), ("Plano de saúde", h.health_plan_name),
                        ("Carteirinha", h.health_plan_number), ("Observações clínicas", h.clinical_notes),
                    ],
                )
            )  # fmt: skip
        sections.append(
            table(
                "Necessidades especiais", ["Categoria", "Descrição", "CID", "Laudo"],
                [
                    (n.get_category_display(), n.diagnosis_description, n.cid_code, n.has_medical_report)
                    for n in p.special_needs.order_by("created_at")
                ],
            )
        )  # fmt: skip
        return sections

    def _roles(self, p: Person) -> list[Section]:
        sections = []
        student = Student.objects.select_related("unit").filter(person=p).first()
        if student is not None:
            links = GuardianshipLink.objects.select_related("guardian").filter(student=student)
            sections += [
                pairs(
                    "Cadastro de aluno",
                    [
                        ("RA", student.registration_number), ("Unidade", student.unit.name),
                        ("Situação", student.get_status_display()), ("Escola anterior", student.previous_school),
                        ("ID no Educacenso", student.inep_student_code),
                    ],
                ),
                table(
                    "Responsáveis", ["Nome", "Parentesco", "Legal", "Financeiro", "Início", "Fim"],
                    [
                        (_name(x.guardian), x.get_relationship_display(), x.is_legal_guardian, x.is_financial,
                         x.valid_from, x.valid_until)
                        for x in links.filter(access_restricted=False).order_by("created_at")
                    ],
                ),
                table(
                    "Adaptações pedagógicas", ["Adaptação", "Onde", "Vigente"],
                    [
                        (a.description, a.get_applies_to_display(), a.is_active)
                        for a in student.accommodations.order_by("created_at")
                    ],
                ),
                # O documento de quem busca é dado dessa outra pessoa: fica fora.
                table(
                    "Autorizados a buscar", ["Nome", "Relação", "Validade"],
                    [(a.name, a.relationship, a.valid_until) for a in student.authorized_pickups.order_by("name")],
                ),
            ]  # fmt: skip
        wards = GuardianshipLink.objects.select_related("student__person").filter(guardian=p, access_restricted=False)
        sections.append(
            table(
                "Alunos sob sua responsabilidade", ["Aluno", "Parentesco", "Legal", "Financeiro"],
                [
                    (_name(x.student.person), x.get_relationship_display(), x.is_legal_guardian, x.is_financial)
                    for x in wards.order_by("created_at")
                ],
            )
        )  # fmt: skip
        teacher = Teacher.objects.filter(person=p).first()
        if teacher is not None:
            sections += [
                pairs(
                    "Cadastro de professor",
                    [
                        ("Titulação", teacher.get_highest_degree_display()), ("Regime", teacher.get_regime_display()),
                        ("Horas semanais", teacher.contracted_weekly_hours), ("Lattes", teacher.lattes_url),
                        ("Em atividade", teacher.is_active),
                    ],
                ),
                table(
                    "Formação", ["Nível", "Curso", "Instituição", "Conclusão"],
                    [
                        (q.get_degree_display(), q.course_name, q.institution_name, q.completion_year)
                        for q in teacher.qualifications.order_by("completion_year")
                    ],
                ),
            ]  # fmt: skip
        staff = Staff.objects.select_related("unit").filter(person=p).first()
        if staff is not None:
            sections.append(
                pairs(
                    "Cadastro de funcionário",
                    [
                        ("Cargo", staff.job_title), ("Setor", staff.department), ("Unidade", staff.unit.name),
                        ("Admissão", staff.hired_on), ("Em atividade", staff.is_active),
                    ],
                )
            )  # fmt: skip
        return sections

    def review_notes(self, subject: DataSubject) -> list[str]:
        restricted = GuardianshipLink.objects.filter(access_restricted=True).filter(
            Q(guardian_id=subject.person_id) | Q(student__person_id=subject.person_id)
        )
        if restricted.exists():
            return [
                "Há vínculo familiar com acesso restrito por decisão judicial. Ele não consta do relatório; "
                "confira com o Jurídico antes de responder."
            ]
        return []

    def blockers(self, subject: DataSubject) -> list[str]:
        return services.anonymization_blockers(Person.objects.get(id=subject.person_id))

    def retentions(self, subject: DataSubject) -> list[str]:
        found = []
        concluded = (Student.Status.GRADUATED, Student.Status.TRANSFERRED)
        if Student.objects.filter(person_id=subject.person_id, status__in=concluded).exists():
            found.append("Cadastro de aluno (RA)")
        if Teacher.objects.filter(person_id=subject.person_id).exists():
            found.append("Registro de professor")
        if Staff.objects.filter(person_id=subject.person_id).exists():
            found.append("Registro de funcionário")
        return found

    def erase(self, subject: DataSubject, reason: str) -> Erased:
        services.anonymize_person(subject.person_id, reason=reason, keep_identity=subject.keep_identity)
        removed = [
            "Contatos, endereços e contatos de emergência",
            "Foto, saúde, necessidades especiais, laudos e comprovantes",
            "Filiação, RG, sexo, cor ou raça e naturalidade",
        ]
        if subject.keep_identity:
            return Erased(removed, ["Nome civil, nascimento, CPF e documentos de identificação"])
        return Erased([*removed, "Nome, nascimento, CPF e todos os documentos digitalizados"])
