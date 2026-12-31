"""Preenche uma escola vazia com dados fictícios coerentes: notas, chamada, mensalidades e uma matrícula a assinar.

As datas partem do dia da execução: o ano letivo está sempre no 3º bimestre, e o painel nunca aparece zerado.
Pessoas passam pelos serviços do cadastro; o volume (chamada, notas, parcelas) é gravado em lote.
Ninguém recebe senha: as contas de professor e de responsável são criadas por convite.
"""

from __future__ import annotations

import random
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db import transaction
from django.db.models import F
from django.utils import timezone

D = Decimal
STAGE_DAYS = 75
DAYS_BEFORE = 170  # 1º e 2º bimestres encerrados, 3º em andamento
PER_CLASS = 12
PASSING = 6
TUITION = D(980)
SUBJECTS = ("Língua Portuguesa", "Matemática", "Ciências", "História", "Geografia", "Arte")
TEACHERS = ("Helena Prado", "Ricardo Bastos", "Lívia Moura", "Sérgio Antunes", "Camila Rocha", "Tiago Valente")
FIRST = ("Alice", "Bernardo", "Cecília", "Daniel", "Elisa", "Felipe", "Giovana", "Henrique", "Isabela", "Joaquim",
         "Larissa", "Miguel", "Natália", "Otávio", "Pedro", "Rafaela", "Samuel",
         "Teresa", "Vicente", "Yasmin")  # fmt: skip
PARENTS = ("Adriana", "Carlos", "Débora", "Eduardo", "Fernanda", "Gustavo", "Juliana", "Marcelo", "Patrícia", "Renato")
LAST = ("Almeida", "Barreto", "Campos", "Diniz", "Farias", "Guimarães", "Lacerda", "Menezes", "Novaes", "Pacheco",
        "Quintela", "Resende", "Sampaio", "Tavares", "Vasconcelos")  # fmt: skip
CONTENTS = ("Apresentação do tema e conversa inicial", "Exercícios em dupla", "Leitura e discussão em grupo",
            "Atividade prática", "Correção da tarefa e dúvidas", "Revisão do conteúdo")  # fmt: skip
SLOTS = ((7, 30), (8, 20), (9, 30), (10, 20), (11, 10))
#: Feriados nacionais de data fixa (mês, dia).
HOLIDAYS = {(1, 1): "Confraternização Universal", (4, 21): "Tiradentes", (5, 1): "Dia do Trabalho",
            (9, 7): "Independência do Brasil", (10, 12): "Nossa Senhora Aparecida", (11, 2): "Finados",
            (11, 15): "Proclamação da República", (11, 20): "Dia da Consciência Negra", (12, 25): "Natal"}  # fmt: skip
CONTRACT = """# Documento de demonstração
Este texto é fictício e serve só para demonstrar a assinatura eletrônica. Não tem valor de contrato.

# Partes
{{instituicao_razao_social}} e {{responsavel_nome}}, CPF {{responsavel_cpf}}, responsável por {{aluno_nome}}.

# Matrícula
{{curso}}, {{serie}}, turma {{turma}}, {{periodo}}.

# Pagamento
{{plano_nome}}: {{plano_parcelas}}. Total de {{plano_valor_total}}."""


@dataclass
class School:
    tenant_id: uuid.UUID
    actor: uuid.UUID
    today: date
    now: datetime
    start: date
    rng: random.Random
    unit: Any = None
    period: Any = None
    stages: list[Any] = field(default_factory=list)
    levels: list[Any] = field(default_factory=list)
    groups: list[Any] = field(default_factory=list)
    sections: dict[uuid.UUID, list[Any]] = field(default_factory=dict)
    teachers: list[Any] = field(default_factory=list)
    free_days: set[date] = field(default_factory=set)
    enrollments: list[Any] = field(default_factory=list)
    members: dict[uuid.UUID, list[Any]] = field(default_factory=dict)
    plan: Any = None

    @property
    def all_sections(self) -> list[Any]:
        return [s for rows in self.sections.values() for s in rows]


def cpf(number: int) -> str:
    """Número válido só na conta dos dígitos."""
    digits = [int(c) for c in f"{number:09d}"]
    for size in (10, 11):
        total = sum(d * w for d, w in zip(digits, range(size, 1, -1), strict=True))
        digits.append(total * 10 % 11 % 10)
    return "".join(map(str, digits))


def fill(tenant_id: uuid.UUID, slug: str, actor: uuid.UUID, signer_email: str) -> list[str]:
    """Preenche a escola do schema atual e devolve os e-mails convidados. Tudo ou nada."""
    today = timezone.localdate()
    school = School(tenant_id, actor, today, timezone.now(), today - timedelta(DAYS_BEFORE), random.Random(2026))  # noqa: S311
    with transaction.atomic():
        _structure(school)
        _teachers(school)
        _classes(school)
        _plan(school)
        family = _students(school)
        _timetables(school)
        _diary(school)
        _tuition(school)
        _payables(school)
        _daily_life(school)
        _stock(school)
        _pending_enrollment(school, signer_email)
        invited = _accounts(school, slug, family)
        _announcements(school, invited[-1][1])
    return [email for email, _ in invited]


def _structure(s: School) -> None:
    from apps.curriculum import models as cur
    from apps.institution import models as ins

    s.unit = ins.Unit.objects.create(code="CENTRO", name="Unidade Centro", kind="school", offers_basic=True)
    s.period = ins.AcademicPeriod.objects.create(
        unit=s.unit, education_level="basic", kind="annual", name=f"Ano letivo {s.start.year}", year=s.start.year,
        start_date=s.start, end_date=s.start + timedelta(4 * STAGE_DAYS), status="in_progress",
        school_weekdays=[1, 2, 3, 4, 5],
    )  # fmt: skip
    for n in range(4):
        first = s.start + timedelta(STAGE_DAYS * n)
        last = first + timedelta(STAGE_DAYS - 1)
        s.stages.append(ins.GradingPeriod.objects.create(
            academic_period=s.period, sequence=n + 1, name=f"{n + 1}º bimestre", start_date=first, end_date=last,
            entry_deadline=last + timedelta(10), status="closed" if last < s.today else "open",
        ))  # fmt: skip
    for n in range((s.period.end_date - s.start).days):
        day = s.start + timedelta(n)
        if title := HOLIDAYS.get((day.month, day.day)):
            s.free_days.add(day)
            ins.CalendarEvent.objects.create(
                unit=s.unit, academic_period=s.period, kind="holiday", title=title, start_date=day, end_date=day,
                suspends_classes=True, is_public=True,
            )  # fmt: skip
    for days, title in ((9, "Reunião de pais e professores"), (24, "Feira de ciências")):
        day = _school_day(s, s.today + timedelta(days))
        ins.CalendarEvent.objects.create(
            unit=s.unit, academic_period=s.period, kind="event", title=title, start_date=day, end_date=day,
            is_public=True,
        )  # fmt: skip

    program = cur.Program.objects.create(
        code="EF1", name="Ensino Fundamental I", education_level="basic", stage="elementary_early"
    )
    cur.ProgramUnit.objects.create(program=program, unit=s.unit)
    subjects = [cur.Subject.objects.create(code=f"D{n}", name=name) for n, name in enumerate(SUBJECTS, 1)]
    for n in range(1, 6):
        # Uma matriz por série: a disciplina só aparece uma vez em cada matriz.
        curriculum = cur.Curriculum.objects.create(
            program=program, code=f"EF1-{n}", version=n, status="active", valid_from_year=s.start.year,
            total_hours=D(160 * len(subjects)), activated_at=s.now,
        )  # fmt: skip
        level = cur.CurriculumLevel.objects.create(curriculum=curriculum, sequence=n, name=f"{n}º ano")
        s.levels.append(level)
        cur.CurriculumComponent.objects.bulk_create(
            cur.CurriculumComponent(curriculum=curriculum, level=level, subject=x, workload_hours=D(160))
            for x in subjects
        )


def _school_day(s: School, day: date) -> date:
    while day.weekday() > 4 or day in s.free_days:  # noqa: PLR2004 (sábado e domingo)
        day += timedelta(1)
    return day


def _teachers(s: School) -> None:
    from apps.people import services as people

    for n, name in enumerate(TEACHERS):
        person = people.create_person(people.PersonInput(name, birth_date=date(1980 + n, 3, 10), cpf=cpf(3_000 + n)))
        s.teachers.append(people.create_teacher(
            person.id, people.TeacherInput(highest_degree="bachelor", regime="hourly")
        ))  # fmt: skip


def _classes(s: School) -> None:
    from apps.curriculum import models as cur

    for level in s.levels:
        room = cur.Room.objects.create(
            unit=s.unit, code=f"S{level.sequence}", name=f"Sala {level.sequence}", capacity=30
        )
        group = cur.ClassGroup.objects.create(
            unit=s.unit, academic_period_id=s.period.id, level=level, name=f"{level.sequence}º A", shift="morning",
            capacity=25, default_room=room, status="open",
        )  # fmt: skip
        s.groups.append(group)
        components = cur.CurriculumComponent.objects.filter(level=level).select_related("subject")
        s.sections[group.id] = cur.Section.objects.bulk_create(
            cur.Section(
                unit_id=s.unit.id, academic_period_id=s.period.id, component=c, class_group=group,
                code=f"{level.sequence}A-{c.subject.code}", shift="morning", status="open",
            ) for c in components.order_by("subject__code")
        )  # fmt: skip
        cur.TeachingAssignment.objects.bulk_create(
            cur.TeachingAssignment(section=x, teacher_id=s.teachers[n].id, valid_from=s.start)
            for n, x in enumerate(s.sections[group.id])
        )


def _plan(s: School) -> None:
    from apps.finance import models as fin

    s.plan = fin.PaymentPlan.objects.create(
        unit_id=s.unit.id, academic_period_id=s.period.id, name=f"Anuidade {s.start.year}", total_amount=TUITION * 12,
        installments_count=12, first_month=s.start.replace(day=1), due_day=10, late_fee_pct=D(2),
        late_interest_pct=D(1),
    )  # fmt: skip
    fin.PaymentPlanLevel.objects.bulk_create(
        fin.PaymentPlanLevel(plan=s.plan, level_id=x.id, unit_id=s.unit.id, academic_period_id=s.period.id)
        for x in s.levels
    )


def _guardian(name: str, number: int, email: str) -> Any:
    from apps.people import services as people

    person = people.create_person(people.PersonInput(
        name, birth_date=date(1980 + number % 14, 1 + number % 12, 1 + number % 28), cpf=cpf(5_000 + number),
        email=email,
    ))  # fmt: skip
    people.set_contacts(person.id, [people.ContactInput(kind="mobile", value=f"1190000{number:04d}", is_primary=True)])
    people.set_addresses(person.id, [people.AddressInput(
        "01000000", "Rua das Acácias", str(100 + number), "Centro", "São Paulo", "SP", is_primary=True
    )])  # fmt: skip
    return person


def _students(s: School) -> Any:
    """Matrículas ativas; a cada quatro alunos, dois são irmãos. Devolve o responsável da primeira família."""
    from apps.enrollment import models as enr
    from apps.people import services as people
    from apps.people.models import Student

    first_family = guardian = None
    surname = ""
    for n in range(PER_CLASS * len(s.groups)):
        # Alterna as séries: irmãos caem em turmas diferentes.
        group = s.groups[n % len(s.groups)]
        if guardian is None or n % 4 != 1:
            surname = f"{LAST[n % len(LAST)]} {LAST[(n * 7 + 4) % len(LAST)]}"
            guardian = _guardian(f"{PARENTS[n % len(PARENTS)]} {surname}", n, f"familia{n}@example.com")
            first_family = first_family or guardian
        birth = date(s.start.year - 5 - group.level.sequence, 1 + n % 12, 1 + n % 28)
        child = people.create_person(
            people.PersonInput(f"{FIRST[(n * 3 + n // 20) % len(FIRST)]} {surname}", birth_date=birth)
        )
        student = people.create_student(child.id, people.StudentInput(unit_id=s.unit.id))
        people.link_guardian(student.id, guardian.id, people.LinkInput(
            relationship="mother" if n % 2 == 0 else "father", is_legal_guardian=True, is_financial=True,
            is_pedagogical=True, lives_with_student=True,
        ))  # fmt: skip
        s.enrollments.append(enr.Enrollment(
            student_id=student.id, unit_id=s.unit.id, academic_period_id=s.period.id,
            program_id=group.level.curriculum.program_id, curriculum_id=group.level.curriculum_id,
            level_id=group.level_id, class_group_id=group.id, financial_guardian_id=guardian.id,
            payment_plan_id=s.plan.id, status="active", imported=True, notes="Matrícula de demonstração.",
            confirmed_at=s.now - timedelta(DAYS_BEFORE + 10 - n % 10),
        ))  # fmt: skip
    enr.Enrollment.objects.bulk_create(s.enrollments)
    # A data de registro é automática; sem isto, todas pareceriam feitas hoje.
    enr.Enrollment.objects.update(created_at=F("confirmed_at") - timedelta(5))
    Student.objects.filter(id__in=[e.student_id for e in s.enrollments]).update(status="active")
    rows = enr.SectionEnrollment.objects.bulk_create(
        enr.SectionEnrollment(enrollment=e, section_id=x.id, start_date=s.start)
        for e in s.enrollments for x in s.sections[e.class_group_id]
    )  # fmt: skip
    members = defaultdict(list)
    for row in rows:
        members[row.section_id].append(row)
    s.members = dict(members)
    return first_family


def _subject_at(group: int, weekday: int, slot: int) -> int:
    """Rodízio em que nenhum professor (um por disciplina) está em duas turmas no mesmo horário."""
    return (group + weekday + slot) % len(SUBJECTS)


def _timetables(s: School) -> None:
    from apps.scheduling import models as sch

    bell = sch.BellSchedule.objects.create(unit_id=s.unit.id, name="Manhã")
    slots = [
        sch.BellSlot.objects.create(
            bell_schedule=bell, start_time=time(h, m), end_time=time(h + (m + 50) // 60, (m + 50) % 60)
        )
        for h, m in SLOTS
    ]  # fmt: skip
    for g, group in enumerate(s.groups):
        table = sch.Timetable.objects.create(
            unit_id=s.unit.id, academic_period_id=s.period.id, class_group_id=group.id, bell_schedule=bell,
            status="published", valid_from=s.start, published_at=s.now,
        )  # fmt: skip
        sch.TimetableEntry.objects.bulk_create(
            sch.TimetableEntry(
                timetable=table, weekday=day + 1, slot=slot, section_id=s.sections[group.id][_subject_at(g, day, n)].id,
                room_id=group.default_room_id,
            ) for day in range(5) for n, slot in enumerate(slots)
        )  # fmt: skip


def _diary(s: School) -> None:
    from apps.academic import models as ac

    scheme = ac.GradingScheme.objects.create(
        name="Bimestral, de 0 a 10", kind="numeric", max_value=D(10), decimal_places=1, rounding="half_up",
        passing_grade=D(PASSING), final_passing_grade=D(5), stage_formula="weighted", final_formula="arithmetic",
        recovery_policy="replace_if_higher", final_recovery_policy="average",
    )  # fmt: skip
    ac.GradingSchemeStage.objects.bulk_create(
        ac.GradingSchemeStage(scheme=scheme, sequence=n, weight=D(1)) for n in range(1, 5)
    )
    ac.GradingSchemeAssignment.objects.bulk_create(
        ac.GradingSchemeAssignment(scheme=scheme, kind="numeric", curriculum_id=x.curriculum_id) for x in s.levels
    )
    hours = _lessons(s)
    # Desempenho próprio de cada aluno: as notas dele variam pouco entre as disciplinas.
    ability = {e.id: min(9.6, max(3.8, s.rng.gauss(7.4, 1.5))) for e in s.enrollments}

    def grade(member: Any) -> Decimal:
        value = min(10.0, max(1.0, s.rng.gauss(ability[member.enrollment_id], 0.8)))
        return D(str(value)).quantize(D("0.1"))

    assessments, scores, results, closures = [], [], [], []
    for section in s.all_sections:
        for stage in s.stages[:3]:
            closed = stage.end_date < s.today
            closed_at = s.now - timedelta((s.today - stage.end_date).days - 5)
            tests = [
                ac.Assessment(
                    section_id=section.id, grading_period_id=stage.id, unit_id=s.unit.id, name=name, max_score=D(10),
                    date=_school_day(s, stage.start_date + timedelta(days)),
                )
                for name, days in ((("Trabalho", 25), ("Prova", 60)) if closed else (("Trabalho", 12),))
            ]  # fmt: skip
            assessments += tests
            for member in s.members[section.id]:
                values = [grade(member) for _ in tests]
                scores += [
                    ac.Score(assessment=t, section_enrollment_id=member.id, value=v)
                    for t, v in zip(tests, values, strict=True)
                ]
                if closed:
                    average = (sum(values, D(0)) / len(values)).quantize(D("0.1"), ROUND_HALF_UP)
                    given, absent = hours[member.id, stage.sequence]
                    results.append(ac.StageResult(
                        section_enrollment_id=member.id, grading_period_id=stage.id, average=average,
                        final_average=average, given_hours=given, absent_hours=absent, closed_at=closed_at,
                    ))  # fmt: skip
            if closed:
                closures.append(ac.DiaryClosure(
                    section_id=section.id, grading_period_id=stage.id, unit_id=s.unit.id,
                    academic_period_id=s.period.id, scheme=scheme, status="closed", closed_at=closed_at,
                ))  # fmt: skip
    ac.Assessment.objects.bulk_create(assessments)
    ac.Score.objects.bulk_create(scores, batch_size=2000)
    ac.StageResult.objects.bulk_create(results, batch_size=2000)
    ac.DiaryClosure.objects.bulk_create(closures)
    ac.Exam.objects.bulk_create(
        ac.Exam(
            section_id=x.id, class_group_id=x.class_group_id, unit_id=s.unit.id, name="Prova do 3º bimestre",
            date=_school_day(s, s.today + timedelta(12 + 2 * (n % len(SUBJECTS)))), start_time=time(8, 0),
            content="Conteúdo visto em aula desde o início do bimestre.", is_published=True,
        ) for n, x in enumerate(s.all_sections)
    )  # fmt: skip


def _lessons(s: School) -> dict[tuple[uuid.UUID, int], tuple[Decimal, Decimal]]:
    """Aulas da grade até hoje, com chamada (menos as de hoje). Devolve horas dadas e faltas por aluno e bimestre."""
    from apps.academic import models as ac

    # Dois alunos faltam bastante, para o acompanhamento de frequência ter o que mostrar.
    absence = {e.id: 0.28 if n in {7, 31} else 0.04 for n, e in enumerate(s.enrollments)}
    hours: dict[tuple[uuid.UUID, int], tuple[Decimal, Decimal]] = defaultdict(lambda: (D(0), D(0)))
    lessons, calls = [], []
    for offset in range(DAYS_BEFORE + 1):
        day = s.start + timedelta(offset)
        if day.weekday() > 4 or day in s.free_days:  # noqa: PLR2004 (sábado e domingo)
            continue
        away = {e.id for e in s.enrollments if s.rng.random() < absence[e.id]}
        for g, group in enumerate(s.groups):
            for slot in range(len(SLOTS)):
                subject = _subject_at(g, day.weekday(), slot)
                section = s.sections[group.id][subject]
                taken = day < s.today
                lesson = ac.Lesson(
                    section_id=section.id, unit_id=s.unit.id, academic_period_id=s.period.id, date=day,
                    class_hours=D(1), content=CONTENTS[(offset + slot) % len(CONTENTS)] if taken else "",
                    teacher_id=s.teachers[subject].id, attendance_taken_at=s.now if taken else None,
                )  # fmt: skip
                lessons.append(lesson)
                for member in s.members[section.id] if taken else ():
                    absent = member.enrollment_id in away
                    calls.append(ac.Attendance(
                        lesson=lesson, section_enrollment_id=member.id, status="absent" if absent else "present",
                        absent_hours=D(absent),
                    ))  # fmt: skip
                    key = member.id, 1 + offset // STAGE_DAYS
                    given, missed = hours[key]
                    hours[key] = given + 1, missed + absent
    ac.Lesson.objects.bulk_create(lessons, batch_size=2000)
    ac.Attendance.objects.bulk_create(calls, batch_size=5000)
    return hours


def _tuition(s: School) -> None:
    from apps.finance import models as fin

    accounts = fin.EnrollmentAccount.objects.bulk_create(
        fin.EnrollmentAccount(
            enrollment_id=e.id, student_id=e.student_id, payer_person_id=e.financial_guardian_id, unit_id=s.unit.id,
            total_amount=s.plan.total_amount, plan=s.plan,
        ) for e in s.enrollments
    )  # fmt: skip
    items, payments = [], []
    for n, account in enumerate(accounts):
        for seq in range(12):
            month = s.plan.first_month.month - 1 + seq
            due = date(s.plan.first_month.year + month // 12, month % 12 + 1, s.plan.due_day)
            # Um em cada oito pagadores está com as duas últimas parcelas em atraso.
            late = n % 8 == 3 and due > s.today - timedelta(60)  # noqa: PLR2004
            paid_on = None if due >= s.today or late else due - timedelta(n % 4)
            item = fin.Installment(
                account=account, sequence=seq + 1, description=f"Parcela {seq + 1}/12", competence=due.replace(day=1),
                due_date=due, original_amount=TUITION, amount=TUITION, status="paid" if paid_on else "open",
                paid_on=paid_on, paid_amount=TUITION if paid_on else None,
            )  # fmt: skip
            items.append(item)
            if paid_on:
                payments.append(fin.Payment(
                    installment=item, paid_on=paid_on, method=("pix", "bank_slip", "card")[n % 3], net_amount=TUITION,
                    punctuality_amount=D(0), fee_amount=D(0), interest_amount=D(0), amount=TUITION,
                    recorded_by=s.actor,
                ))  # fmt: skip
    fin.Installment.objects.bulk_create(items)
    fin.Payment.objects.bulk_create(payments)


def _payables(s: School) -> None:
    from apps.finance import models as fin

    rows = (
        ("Energia Exemplo", "Energia elétrica", "Conta de energia", D("1840.50"), -12, "paid"),
        ("Papelaria Exemplo", "Material de escritório", "Papel e toner", D("690.00"), 6, "open"),
        ("Manutenção Exemplo", "Manutenção predial", "Revisão dos ventiladores", D("1250.00"), 15, "pending"),
        ("Limpeza Exemplo", "Limpeza", "Produtos de limpeza", D("430.90"), -3, "open"),
    )
    for supplier, category, description, amount, days, status in rows:
        due = s.today + timedelta(days)
        item = fin.Payable.objects.create(
            unit_id=s.unit.id, supplier=fin.Supplier.objects.create(name=supplier),
            category=fin.ExpenseCategory.objects.create(name=category), description=description,
            competence=due.replace(day=1), due_date=due, amount=amount, status=status, series_id=uuid.uuid4(),
            requested_by=s.actor, decided_by=None if status == "pending" else s.actor,
            decided_at=None if status == "pending" else s.now,
        )  # fmt: skip
        if status == "paid":
            fin.PayablePayment.objects.create(
                payable=item, paid_on=due, method="pix", discount_amount=D(0), charges_amount=D(0), amount=amount,
                recorded_by=s.actor,
            )  # fmt: skip


def _daily_life(s: School) -> None:
    from apps.pedagogical import models as ped

    late, forgot, conflict = (
        ped.OccurrenceType.objects.create(name=name, severity=severity)
        for name, severity in (
            ("Atraso na entrada", "light"), ("Material esquecido", "light"), ("Conflito com colega", "medium"),
        )
    )  # fmt: skip
    rows = (
        (0, late, 2, "Chegou 20 minutos depois do início da aula.", "published", "Aluno chegou atrasado hoje.", False),
        (13, conflict, 5, "Discussão no recreio, resolvida com conversa.", "published",
         "Conversamos com os alunos sobre o ocorrido no recreio.", True),
        (22, forgot, 1, "Não trouxe o livro de Matemática.", "open", "", False),
    )  # fmt: skip
    for n, kind, days, text, status, message, ack in rows:
        enrollment, sent = s.enrollments[n], status == "published"
        ped.Occurrence.objects.create(
            type=kind, student_id=enrollment.student_id, unit_id=s.unit.id, class_group_id=enrollment.class_group_id,
            occurred_on=s.today - timedelta(days), description=text, status=status, recorded_by=s.actor,
            measure=("verbal_warning" if ack else "none") if sent else "", family_message=message,
            requires_acknowledgement=ack, published_at=s.now if sent else None, decided_by=s.actor if sent else None,
        )  # fmt: skip


def _stock(s: School) -> None:
    from apps.supplies import models as sup

    place = sup.StockLocation.objects.create(unit_id=s.unit.id, name="Almoxarifado central")
    for name, category, measure, quantity, minimum in (
        ("Papel A4", "Escritório", "ream", 42, 20), ("Caneta para quadro branco", "Sala de aula", "unit", 8, 15),
        ("Álcool 70%", "Limpeza", "l", 25, 10), ("Cartolina", "Sala de aula", "unit", 120, 50),
    ):  # fmt: skip
        item = sup.StockItem.objects.create(name=name, category=category, measure=measure)
        sup.StockLevel.objects.create(item=item, location=place, quantity=D(quantity), minimum=D(minimum))
        sup.StockMovement.objects.create(
            kind="entry", item=item, location=place, quantity=D(quantity), balance=D(quantity),
            note="Saldo inicial de demonstração.", recorded_by=s.actor,
        )  # fmt: skip


def _pending_enrollment(s: School, signer_email: str) -> None:
    from apps.documents.interfaces import publish_template
    from apps.enrollment import services as enrollment
    from apps.enrollment.contracts import TEMPLATE_CODE
    from apps.people import services as people

    publish_template(TEMPLATE_CODE, title="Contrato de demonstração", body=CONTRACT, actor_id=s.actor)
    guardian = _guardian("Marta Exemplo da Assinatura", 999, signer_email)
    child = people.create_person(
        people.PersonInput("Aurora Exemplo da Assinatura", birth_date=date(s.start.year - 6, 4, 15))
    )
    student = people.create_student(child.id, people.StudentInput(unit_id=s.unit.id))
    people.link_guardian(student.id, guardian.id, people.LinkInput(
        relationship="mother", is_legal_guardian=True, is_financial=True, is_pedagogical=True
    ))  # fmt: skip
    enrollment.create_enrollment(
        enrollment.EnrollmentInput(student.id, s.groups[0].id, guardian.id, payment_plan_id=s.plan.id),
        can_override_capacity=False,
    )


def _accounts(s: School, slug: str, guardian: Any) -> list[tuple[str, uuid.UUID]]:
    """Convites de um professor e de um responsável, já ligados ao cadastro deles."""
    from apps.access.services import assign_role
    from apps.identity.interfaces import invite_user
    from apps.people.models import Person

    invited = []
    for role, person_id in (("teacher", s.teachers[0].person_id), ("guardian", guardian.id)):
        email = f"{'professora' if role == 'teacher' else 'familia'}.{slug}@example.com"
        person = Person.objects.get(id=person_id)
        user_id = invite_user(s.tenant_id, email, person.full_name, invited_by=s.actor)
        assign_role(user_id=user_id, role_code=role, unit_id=None, actor_id=None)
        Person.objects.filter(id=person_id).update(user_id=user_id, email=email)
        invited.append((email, user_id))
    return invited


def _announcements(s: School, guardian: uuid.UUID) -> None:
    from apps.communication import models as com

    for days, title, body in (
        (6, "Reunião de pais e professores", "A reunião do bimestre está no calendário. Contamos com a sua presença."),
        (1, "Feira de ciências", "Os alunos apresentarão os projetos das turmas. As famílias estão convidadas."),
    ):
        sent = s.now - timedelta(days)
        item = com.Announcement.objects.create(
            title=title, body=body, status="published", unit_ids=[], role_codes=["guardian"], class_group_ids=[],
            published_at=sent, published_by=s.actor, recipients_total=1,
        )  # fmt: skip
        com.AnnouncementRecipient.objects.create(announcement=item, user_id=guardian, delivered_at=sent)
