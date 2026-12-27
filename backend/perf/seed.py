"""Gera uma escola fictícia com o volume do piloto multiplicado por 3 (roadmap §8, C9.1).

    DJANGO_SETTINGS_MODULE=config.settings.perf python -m perf.seed --students 4500

Recria o banco de medição do zero. Nenhum dado é real: nomes combinados e CPFs sequenciais.
"""

from __future__ import annotations

import argparse
import random
import sys
import time
import uuid
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import django

D = Decimal
SLUG = "perf"
PASSWORD = "Volume-de-teste-2026"  # noqa: S105 — só existe no banco descartável de medição
UNITS = 3
CLASS_SIZE = 28
LEVELS = 9
LESSONS_PER_SECTION = 100
SUBJECTS = ("Português", "Matemática", "Ciências", "História", "Geografia", "Inglês", "Arte", "Educação Física")
FIRST = [
    "Ana",
    "Bruno",
    "Caio",
    "Davi",
    "Elisa",
    "Fábio",
    "Gabriela",
    "Heitor",
    "Íris",
    "João",
    "Karina",
    "Lucas",
    "Marina",
    "Nina",
    "Otávio",
    "Paula",
]
MIDDLE = [
    "Alves",
    "Barbosa",
    "Cardoso",
    "Duarte",
    "Esteves",
    "Freitas",
    "Guedes",
    "Holanda",
    "Ibiapina",
    "Jardim",
    "Klein",
    "Lacerda",
]
LAST = [
    "Machado",
    "Nogueira",
    "Oliveira",
    "Pereira",
    "Queiroz",
    "Ramos",
    "Silva",
    "Teixeira",
    "Uchôa",
    "Vieira",
    "Xavier",
    "Zanetti",
]

rng = random.Random(2026)


def log(text: str) -> None:
    sys.stdout.write(f"{time.strftime('%H:%M:%S')} {text}\n")
    sys.stdout.flush()


def recreate_database() -> None:
    import psycopg
    from django.conf import settings
    from psycopg import sql

    db = settings.DATABASES["default"]
    name = db["NAME"]
    if not name.endswith("_perf"):
        raise SystemExit("Banco recusado: o nome precisa terminar em _perf.")
    params = {"host": db["HOST"], "port": db["PORT"], "user": db["USER"], "password": db["PASSWORD"]}
    with psycopg.connect(dbname="postgres", autocommit=True, **params) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


def cpf(number: int) -> str:
    digits = [int(c) for c in f"{number:09d}"]
    for size in (10, 11):
        rest = sum(d * w for d, w in zip(digits, range(size, 1, -1), strict=True)) * 10 % 11
        digits.append(rest % 10)
    return "".join(map(str, digits))


def person_name() -> str:
    return f"{rng.choice(FIRST)} {rng.choice(MIDDLE)} {rng.choice(LAST)}"


def bulk(model: Any, rows: Iterable[Any]) -> list[Any]:
    created: list[Any] = model.objects.bulk_create(list(rows), batch_size=2000)
    log(f"{model.__name__}: {len(created)}")
    return created


def seed_tenant() -> Any:
    from django.core.management import call_command

    from apps.platform.models import Module, Plan
    from apps.platform.services.catalog import set_tenant_module
    from apps.platform.services.tenants import NewTenant, create_tenant, provision_tenant

    call_command("migrate_schemas", shared=True, verbosity=0)
    Plan.objects.get_or_create(
        code="perf", defaults={"name": "Medição", "max_active_students": 50_000, "monthly_price": D(0)}
    )
    tenant = create_tenant(
        NewTenant(SLUG, "Escola de Medição", "Escola de Medição", "11222333000181", "perf",
                  "perf@example.com", "admin@perf.example.com", "Administração"),
        enqueue=False,
    )  # fmt: skip
    tenant = provision_tenant(tenant.id, "admin@perf.example.com", "Administração")
    for module in Module.objects.filter(is_core=False):
        set_tenant_module(tenant, module.code, enabled=True, reason="Medição de desempenho")
    log(f"tenant {tenant.schema_name}")
    return tenant


def make_users(tenant: Any, people: list[tuple[str, str]], role: str) -> list[Any]:
    """Usuários ativos com o perfil na instituição inteira; todos com a mesma senha de medição."""
    from django.contrib.auth.hashers import make_password
    from django.utils import timezone

    from apps.access.models import Role, RoleAssignment
    from apps.identity.models import TenantMembership, User

    now, hashed = timezone.now(), make_password(PASSWORD)
    users = bulk(User, (User(email=email, display_name=name, password=hashed, email_verified_at=now,
                             password_changed_at=now) for email, name in people))  # fmt: skip
    bulk(TenantMembership, (TenantMembership(user=u, tenant=tenant, status="active", activated_at=now) for u in users))
    role_id = Role.objects.get(code=role).id
    bulk(RoleAssignment, (RoleAssignment(user=u, role_id=role_id) for u in users))
    return users


def seed_school(tenant: Any, students_total: int, audit_total: int = 500_000) -> None:
    from django.db import connection
    from django.utils import timezone

    from apps.academic import models as ac
    from apps.communication import models as com
    from apps.curriculum import models as cur
    from apps.enrollment import models as enr
    from apps.finance import models as fin
    from apps.identity.models import User
    from apps.institution import models as ins
    from apps.people import models as ppl

    today, now = timezone.localdate(), timezone.now()
    start = today - timedelta(days=230)

    # ------------------------------------------------------------ estrutura
    units = bulk(ins.Unit, (ins.Unit(code=f"U{n}", name=f"Unidade {n}", kind="school", offers_basic=True)
                            for n in range(1, UNITS + 1)))  # fmt: skip
    spans = (("closed", start - timedelta(days=365)), ("in_progress", start), ("planned", start + timedelta(days=365)))
    periods = {
        (unit.id, status): ins.AcademicPeriod(
            unit=unit, education_level="basic", kind="annual", name=f"Ano letivo {first.year}", year=first.year,
            start_date=first, end_date=first + timedelta(days=300), status=status,
        )
        for unit in units for status, first in spans
    }  # fmt: skip
    bulk(ins.AcademicPeriod, periods.values())
    stages = {
        (period.id, n): ins.GradingPeriod(
            academic_period=period, sequence=n, name=f"{n}º bimestre",
            start_date=period.start_date + timedelta(days=75 * (n - 1)),
            end_date=period.start_date + timedelta(days=75 * n - 1),
            entry_deadline=period.start_date + timedelta(days=75 * n + 10),
            status="closed" if period.status == "closed" or (period.status == "in_progress" and n <= 3) else "open",
        )
        for period in periods.values() for n in range(1, 5)
    }  # fmt: skip
    bulk(ins.GradingPeriod, stages.values())
    program = cur.Program.objects.create(
        code="EF", name="Ensino Fundamental", education_level="basic", stage="elementary_early"
    )
    bulk(cur.ProgramUnit, (cur.ProgramUnit(program=program, unit=u) for u in units))
    # Uma matriz por série: o componente é único por matriz e disciplina.
    curricula = bulk(cur.Curriculum, (
        cur.Curriculum(program=program, code=f"EF-{n}", version=n, status="active", valid_from_year=start.year - 2,
                       total_hours=D(800), activated_at=now) for n in range(1, LEVELS + 1)))  # fmt: skip
    levels = bulk(
        cur.CurriculumLevel,
        (cur.CurriculumLevel(curriculum=c, sequence=n, name=f"{n}º ano") for n, c in enumerate(curricula, 1)),
    )
    subjects = bulk(cur.Subject, (cur.Subject(code=f"D{n}", name=name) for n, name in enumerate(SUBJECTS)))
    components = {
        lv.id: [cur.CurriculumComponent(curriculum=lv.curriculum, level=lv, subject=s, workload_hours=D(100))
                for s in subjects] for lv in levels
    }  # fmt: skip
    bulk(cur.CurriculumComponent, (c for rows in components.values() for c in rows))

    # ------------------------------------------------------------ pessoas
    child_people = bulk(ppl.Person, (
        ppl.Person(full_name=person_name(), birth_date=date(start.year - 7 - n % 9, 1 + n % 12, 1 + n % 28),
                   cpf=cpf(100_000_000 + n)) for n in range(students_total)))  # fmt: skip
    students = bulk(ppl.Student, (
        ppl.Student(person=p, registration_number=f"{start.year}{n:06d}", unit=units[n % UNITS], status="active",
                    is_complete=True) for n, p in enumerate(child_people)))  # fmt: skip
    # Um quarto dos alunos tem irmão na escola: a família é compartilhada.
    family_of: list[int] = []
    for n in range(students_total):
        family_of.append(family_of[-1] if n and n % 4 == 0 else (family_of[-1] + 1 if n else 0))
    families = family_of[-1] + 1
    adult_names = [person_name() for _ in range(families * 2)]
    guardian_users = make_users(
        tenant, [(f"resp{n}@perf.example.com", adult_names[n]) for n in range(families)], "guardian"
    )
    adults = bulk(ppl.Person, (
        ppl.Person(full_name=name, birth_date=date(1980 + n % 15, 1 + n % 12, 1 + n % 28), cpf=cpf(200_000_000 + n),
                   email=f"resp{n}@perf.example.com", user=guardian_users[n] if n < families else None)
        for n, name in enumerate(adult_names)))  # fmt: skip
    bulk(ppl.PersonContact, (ppl.PersonContact(person=p, kind="mobile", value=f"859{n:08d}", is_primary=True)
                             for n, p in enumerate(adults)))  # fmt: skip
    bulk(ppl.Address, (
        ppl.Address(person=p, postal_code="60000000", street="Rua das Flores", number=str(n), district="Centro",
                    city_name="Fortaleza", state="CE", is_primary=True)
        for n, p in enumerate([*child_people, *adults])))  # fmt: skip
    bulk(ppl.GuardianshipLink, (
        ppl.GuardianshipLink(student=s, guardian=adults[family_of[n] + shift], relationship=kind,
                             is_legal_guardian=True, is_pedagogical=True, is_financial=not shift)
        for n, s in enumerate(students) for kind, shift in (("mother", 0), ("father", families))))  # fmt: skip
    bulk(ppl.PersonDocument, (
        ppl.PersonDocument(person=p, kind=kind, document_id=uuid.uuid4(),
                           status="pending" if n % 9 == 0 else "verified")
        for n, p in enumerate(child_people) for kind in ("birth_certificate", "vaccination_card")))  # fmt: skip

    # ------------------------------------------------------------ equipe
    for role in ("director", "secretary", "finance", "supervisor", "dpo"):
        make_users(tenant, [(f"{role}{n}@perf.example.com", person_name()) for n in range(3)], role)
    classes_per_level = max(1, round(students_total / UNITS / LEVELS / CLASS_SIZE))
    teachers_total = max(8, UNITS * LEVELS * classes_per_level * len(SUBJECTS) // 16)
    names = [person_name() for _ in range(teachers_total)]
    teacher_users = make_users(tenant, [(f"prof{n}@perf.example.com", x) for n, x in enumerate(names)], "teacher")
    teachers = bulk(ppl.Teacher, (
        ppl.Teacher(person=p, highest_degree="bachelor", regime="hourly") for p in bulk(ppl.Person, (
            ppl.Person(full_name=x, birth_date=date(1985, 1, 1 + n % 28), cpf=cpf(300_000_000 + n),
                       user=teacher_users[n]) for n, x in enumerate(names)))))  # fmt: skip

    # ------------------------------------------------------------ turmas (anterior, atual e próxima)
    groups: dict[tuple[uuid.UUID, str], list[Any]] = {}
    for unit in units:
        for status, _ in spans:
            groups[unit.id, status] = [
                cur.ClassGroup(unit=unit, academic_period_id=periods[unit.id, status].id, level=lv,
                               name=f"{lv.sequence}º {chr(65 + n)}", shift="morning" if n % 2 else "afternoon",
                               capacity=CLASS_SIZE + 7,
                               status={"closed": "closed", "in_progress": "open", "planned": "planned"}[status])
                for lv in levels for n in range(classes_per_level)
            ]  # fmt: skip
    all_groups = bulk(cur.ClassGroup, (g for rows in groups.values() for g in rows))
    sections = {
        g.id: [cur.Section(unit_id=g.unit_id, academic_period_id=g.academic_period_id, component=c, class_group=g,
                           code=f"{g.name}-{c.subject.code}".replace(" ", ""), shift=g.shift,
                           status={"closed": "closed", "open": "open", "planned": "planned"}[g.status])
               for c in components[g.level_id]] for g in all_groups
    }  # fmt: skip
    all_sections = bulk(cur.Section, (s for rows in sections.values() for s in rows))
    current_ids = {p.id for (_, status), p in periods.items() if status == "in_progress"}
    current = [s for s in all_sections if s.academic_period_id in current_ids]
    teacher_of = {s.id: teachers[n % teachers_total] for n, s in enumerate(current)}
    bulk(
        cur.TeachingAssignment,
        (cur.TeachingAssignment(section=s, teacher_id=teacher_of[s.id].id, valid_from=start) for s in current),
    )

    # ------------------------------------------------------------ financeiro: planos
    plans = {}
    for (unit_id, status), period in periods.items():
        plans[unit_id, status] = fin.PaymentPlan(
            unit_id=unit_id, academic_period_id=period.id, name=f"Anual {period.year}", total_amount=D(12000),
            installments_count=12, first_month=period.start_date.replace(day=1), due_day=10,
            late_fee_pct=D(2), late_interest_pct=D(1),
        )  # fmt: skip
    bulk(fin.PaymentPlan, plans.values())
    bulk(fin.PaymentPlanLevel, (
        fin.PaymentPlanLevel(plan=p, level_id=lv.id, unit_id=p.unit_id, academic_period_id=p.academic_period_id)
        for p in plans.values() for lv in levels))  # fmt: skip

    # ------------------------------------------------------------ matrículas do ano anterior e do atual
    enrollments: list[Any] = []
    for status in ("closed", "in_progress"):
        for n, student in enumerate(students):
            options = groups[student.unit_id, status]
            group = options[(n // UNITS) % len(options)]
            level = group.level
            enrollments.append(enr.Enrollment(
                student_id=student.id, unit_id=student.unit_id, academic_period_id=group.academic_period_id,
                program_id=program.id, curriculum_id=level.curriculum_id, level_id=level.id, class_group_id=group.id,
                financial_guardian_id=adults[family_of[n]].id, kind="new" if status == "closed" else "re_enrollment",
                status="completed" if status == "closed" else "active", confirmed_at=now - timedelta(days=240),
            ))  # fmt: skip
    bulk(enr.Enrollment, enrollments)
    active = [e for e in enrollments if e.status == "active"]
    links = bulk(enr.SectionEnrollment, (
        enr.SectionEnrollment(enrollment=e, section_id=s.id, start_date=start,
                              status="active" if e.status == "active" else "ended")
        for e in enrollments for s in sections[e.class_group_id]))  # fmt: skip
    bulk(enr.Contract, (
        enr.Contract(enrollment=e, template_id=uuid.uuid4(), template_version=1, document_id=uuid.uuid4(),
                     document_sha256="0" * 64, signer_person_id=e.financial_guardian_id, provider="fake",
                     external_id=str(e.id), status="signed", sent_at=now, signed_at=now) for e in active))  # fmt: skip
    bulk(enr.ReEnrollmentCampaign, (
        enr.ReEnrollmentCampaign(unit_id=u.id, from_period_id=periods[u.id, "in_progress"].id,
                                 to_period_id=periods[u.id, "planned"].id, opens_on=today - timedelta(days=5),
                                 closes_on=today + timedelta(days=30)) for u in units))  # fmt: skip

    # ------------------------------------------------------------ parcelas, cobranças e baixas
    accounts = bulk(fin.EnrollmentAccount, (
        fin.EnrollmentAccount(enrollment_id=e.id, student_id=e.student_id, payer_person_id=e.financial_guardian_id,
                              unit_id=e.unit_id, total_amount=D(12000),
                              plan=plans[e.unit_id, (e.status == "active" and "in_progress") or "closed"])
        for e in enrollments))  # fmt: skip
    installments = []
    for n, account in enumerate(accounts):
        for seq in range(1, 13):
            month = account.plan.first_month.month - 2 + seq
            due = date(account.plan.first_month.year + month // 12, month % 12 + 1, 10)
            paid = due < today and (n % 10 != 0 or due < today - timedelta(days=100))  # 10% de inadimplência recente
            installments.append(fin.Installment(
                account=account, sequence=seq, description=f"Parcela {seq}/12", competence=due.replace(day=1),
                due_date=due, original_amount=D(1000), amount=D(1000), status="paid" if paid else "open",
                paid_on=due if paid else None, paid_amount=D(1000) if paid else None,
            ))  # fmt: skip
    bulk(fin.Installment, installments)
    bulk(
        fin.Payment,
        (
            fin.Payment(
                installment=i,
                paid_on=i.due_date,
                method="pix",
                net_amount=D(1000),
                punctuality_amount=D(0),
                fee_amount=D(0),
                interest_amount=D(0),
                amount=D(1000),
            )
            for i in installments
            if i.status == "paid"
        ),
    )
    bulk(fin.Charge, (
        fin.Charge(installment=i, provider="fake", external_id=str(i.id), amount=D(1000), due_date=i.due_date,
                   late_fee_pct=D(2), late_interest_pct=D(1), punctuality_pct=D(0),
                   status="paid" if i.status == "paid" else "issued", issued_at=now)
        for i in installments if i.due_date <= today + timedelta(days=40)))  # fmt: skip

    # ------------------------------------------------------------ avaliação
    scheme = ac.GradingScheme.objects.create(
        name="Bimestral", kind="numeric", max_value=D(10), decimal_places=1, rounding="half_up", passing_grade=D(6),
        final_passing_grade=D(5), stage_formula="weighted", final_formula="arithmetic",
        recovery_policy="replace_if_higher", final_recovery_policy="average",
    )  # fmt: skip
    bulk(ac.GradingSchemeStage, (ac.GradingSchemeStage(scheme=scheme, sequence=n, weight=D(1)) for n in range(1, 5)))
    bulk(
        ac.GradingSchemeAssignment,
        (ac.GradingSchemeAssignment(scheme=scheme, kind="numeric", curriculum_id=c.id) for c in curricula),
    )
    roster: dict[uuid.UUID, list[Any]] = {}
    for link in links:
        roster.setdefault(link.section_id, []).append(link)
    assessments = bulk(ac.Assessment, (
        ac.Assessment(section_id=s.id, grading_period_id=stages[s.academic_period_id, n].id, unit_id=s.unit_id,
                      name=f"Prova {k}", max_score=D(10), date=stages[s.academic_period_id, n].start_date)
        for s in current for n in range(1, 5) for k in (1, 2)))  # fmt: skip
    bulk(ac.Score, (
        ac.Score(assessment=a, section_enrollment_id=link.id, value=D(rng.randint(40, 100)) / 10)
        for a in assessments for link in roster.get(a.section_id, [])))  # fmt: skip
    bulk(ac.StageResult, (
        ac.StageResult(section_enrollment_id=link.id, grading_period_id=stages[s.academic_period_id, n].id,
                       average=D("7.5"), final_average=D("7.5"), given_hours=D(25), absent_hours=D(1),
                       closed_at=now if n <= 3 else None)
        for s in current for link in roster.get(s.id, []) for n in range(1, 5)))  # fmt: skip
    bulk(ac.DiaryClosure, (
        ac.DiaryClosure(section_id=s.id, grading_period_id=stages[s.academic_period_id, n].id, unit_id=s.unit_id,
                        academic_period_id=s.academic_period_id, scheme=scheme, status="closed", closed_at=now)
        for s in current for n in range(1, 4)))  # fmt: skip
    bulk(
        ac.Exam,
        (
            ac.Exam(
                section_id=s.id,
                class_group_id=s.class_group_id,
                unit_id=s.unit_id,
                name="Avaliação bimestral",
                date=today + timedelta(days=3 + n % 20),
                is_published=True,
            )
            for n, s in enumerate(current)
        ),
    )

    # resultado final do ano anterior
    old_groups = [g for (_, status), rows in groups.items() if status == "closed" for g in rows]
    class_results = {r.class_group_id: r for r in bulk(ac.ClassResult, (
        ac.ClassResult(class_group_id=g.id, unit_id=g.unit_id, academic_period_id=g.academic_period_id,
                       status="published", computed_at=now, published_at=now) for g in old_groups))}  # fmt: skip
    results = bulk(ac.EnrollmentResult, (
        ac.EnrollmentResult(class_result=class_results[e.class_group_id], enrollment_id=e.id, student_id=e.student_id,
                            base_status="approved", status="approved", given_hours=D(800), absent_hours=D(20),
                            attendance_pct=D("97.5"), min_attendance_pct=D(75))
        for e in enrollments if e.status == "completed"))  # fmt: skip
    group_of = {e.id: e.class_group_id for e in enrollments}
    bulk(ac.FinalResult, (
        ac.FinalResult(result=r, component_id=s.component_id, section_id=s.id, subject_name=s.component.subject.name,
                       workload_hours=D(100), scheme=scheme, stages_count=4, year_average=D("7.5"),
                       final_average=D("7.5"), given_hours=D(100), absent_hours=D(3), status="approved")
        for r in results for s in sections[group_of[r.enrollment_id]]))  # fmt: skip

    # aulas e chamadas: 100 aulas por turma-disciplina, 6% de faltas
    days = [start + timedelta(days=n) for n in range((today - start).days) if (start + timedelta(days=n)).weekday() < 5]
    bulk(ac.Lesson, (
        ac.Lesson(section_id=s.id, unit_id=s.unit_id, academic_period_id=s.academic_period_id,
                  date=days[n * len(days) // LESSONS_PER_SECTION], class_hours=D(1), content="Conteúdo da aula",
                  teacher_id=teacher_of[s.id].id, attendance_taken_at=now)
        for s in current for n in range(LESSONS_PER_SECTION)))  # fmt: skip
    with connection.cursor() as cursor:
        cursor.execute(
            """INSERT INTO academic_attendance
                 (id, created_at, updated_at, lesson_id, section_enrollment_id, status, absent_hours, justification)
               SELECT gen_random_uuid(), now(), now(), l.id, se.id,
                      CASE WHEN r.absent THEN 'absent' ELSE 'present' END, CASE WHEN r.absent THEN 1 ELSE 0 END, ''
                 FROM academic_lesson l
                 JOIN enrollment_section_enrollment se ON se.section_id = l.section_id
                CROSS JOIN LATERAL (SELECT abs(hashtext(l.id::text || se.id::text)) % 100 < 6 AS absent) r"""
        )
        log(f"Attendance: {cursor.rowcount}")

    # ------------------------------------------------------------ comunicação e auditoria
    announcements = bulk(com.Announcement, (
        com.Announcement(title=f"Comunicado {n}", body="Texto do comunicado. " * 20, status="published",
                         unit_ids=[], role_codes=["guardian"], published_at=now - timedelta(days=n),
                         recipients_total=families) for n in range(60)))  # fmt: skip
    bulk(com.AnnouncementRecipient, (
        com.AnnouncementRecipient(announcement=a, user_id=u.id, delivered_at=now, read_at=now if n % 3 else None)
        for a in announcements for n, u in enumerate(guardian_users)))  # fmt: skip
    actor = User.objects.get(email="admin@perf.example.com")
    with connection.cursor() as cursor:
        cursor.execute(
            """INSERT INTO audit_entry
                 (id, occurred_at, actor_id, actor_type, active_role, action, outcome, entity_type, entity_id, changes,
                  fields_viewed, reason, user_agent, request_id, correlation_id)
               SELECT gen_random_uuid(), now() - (random() * 28) * interval '1 day', %s, 'user', '',
                      'update', 'success',
                      'people.Person', (%s::uuid[])[1 + n %% %s], '{"full_name": {"from": "A", "to": "B"}}', '{}',
                      '', '', '', ''
                 FROM generate_series(1, %s) n""",
            [actor.id, [p.id for p in child_people], len(child_people), audit_total],
        )
        log(f"AuditEntry: {cursor.rowcount}")


def seed_all(students_total: int, audit_total: int = 500_000) -> Any:
    """Recria o banco com a escola completa e devolve o tenant."""
    from django.contrib.auth.hashers import make_password
    from django_tenants.utils import tenant_context

    from apps.identity.models import TenantMembership, User

    recreate_database()
    tenant = seed_tenant()
    with tenant_context(tenant):
        seed_school(tenant, students_total, audit_total)
    User.objects.filter(email="admin@perf.example.com").update(password=make_password(PASSWORD), is_active=True)
    TenantMembership.objects.filter(user__email="admin@perf.example.com").update(status="active")
    return tenant


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--students", type=int, default=4500)
    options = parser.parse_args()
    django.setup()
    from django.db import connection

    seed_all(options.students)
    with connection.cursor() as cursor:
        cursor.execute("ANALYZE")
        cursor.execute("SELECT pg_size_pretty(pg_database_size(current_database()))")
        log(f"tamanho do banco: {cursor.fetchone()[0]}")


if __name__ == "__main__":
    main()
