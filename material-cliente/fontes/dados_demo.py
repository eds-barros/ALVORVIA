"""Escola fictícia usada nas imagens dos manuais e da apresentação.

Rodar em ``backend/``, com o Postgres de desenvolvimento ligado:

    PYTHONPATH=. python ../material-cliente/fontes/dados_demo.py

Recria o banco ``alvorvia_demo_perf``. Pessoas, valores e textos são inventados.
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from decimal import Decimal as D  # noqa: N817
from typing import Any

import django

DATABASE = "alvorvia_demo_perf"
STUDENTS = 360
RE_ENROLLMENTS = 9
FRIDAY = 4
STAFF = {
    "admin": "Carla Menezes", "director0": "Renata Prado", "secretary0": "Joana Ribeiro",
    "finance0": "Marcos Teles", "supervisor0": "Lúcia Andrade", "dpo0": "Paulo Vidal", "prof0": "Beatriz Nunes",
}  # fmt: skip
UNITS = ("Unidade Centro", "Unidade Jardim", "Unidade Parque")
ANNOUNCEMENTS = (
    ("Reunião de pais do 4º bimestre", "A reunião será no auditório, às 19h. Contamos com a sua presença.", True),
    ("Entrega dos boletins", "Os boletins do 3º bimestre já estão no portal, em Acadêmico.", False),
    ("Feira de ciências", "Os trabalhos serão apresentados no pátio. As famílias estão convidadas.", False),
    ("Campanha de vacinação", "Traga a carteira de vacinação atualizada até o fim do mês.", True),
    ("Uniforme de educação física", "Nos dias de aula prática, o aluno deve vir com o uniforme completo.", False),
)
EVENTS = (
    ("event", "Feira de ciências", 4, 0, False), ("deadline", "Prazo de notas do 4º bimestre", 9, 0, False),
    ("holiday", "Feriado", 6, 0, True), ("event", "Reunião de pais", 12, 0, False),
    ("non_school_day", "Conselho de classe", 17, 0, True),
)  # fmt: skip


def exams_on_weekdays(today: date) -> None:
    """A base de medição marca uma prova por dia corrido; aqui elas ficam de segunda a sexta."""
    from apps.academic.models import Exam

    by_date: dict[date, list[Any]] = {}
    for exam_id, day in Exam.objects.filter(date__gte=today).order_by("date").values_list("id", "date"):
        by_date.setdefault(day, []).append(exam_id)
    target = today + timedelta(days=14 - today.weekday())
    for ids in by_date.values():
        while target.weekday() > FRIDAY:
            target += timedelta(days=1)
        Exam.objects.filter(id__in=ids).update(date=target)
        target += timedelta(days=1)


def requests_and_reminders() -> None:
    """Pedidos de privacidade, um termo e a régua sugerida, criados pelos serviços do sistema."""
    from apps.finance import dunning
    from apps.identity.models import User
    from apps.privacy import services as privacy

    def user(login: str) -> Any:
        return User.objects.get(email=f"{login}@perf.example.com")

    from apps.people.models import Person

    privacy.publish_term(
        "Uso de imagem",
        "Texto fictício. A escola pode usar fotos do aluno em murais e no site, em atividades escolares.",
        actor_id=user("dpo0").id,
    )
    for login, kind, details in (
        ("resp1", "access", ""),
        ("resp2", "correction", "O nome da rua no meu endereço está errado."),
        ("resp3", "access", ""),
    ):
        who = user(login)
        privacy.open_from_portal(who.id, Person.objects.get(user_id=who.id).id, kind, details)
    dunning.create_suggested()


def spread_grades() -> None:
    """O gerador dá a mesma média a todos; aqui cada aluno recebe a sua, para o gráfico de desempenho ter faixas.

    Muda só as etapas fechadas. O resultado anual continua o do gerador.
    """
    from apps.academic.models import StageResult
    from apps.enrollment.models import SectionEnrollment

    grades = [D(g) for g in ("9.4", "8.1", "7.6", "6.3", "8.7", "7.2", "9.1", "5.8", "7.9", "8.4", "6.7", "7.4", "4.6")]
    students = SectionEnrollment.objects.order_by("enrollment_id").values_list("enrollment_id", flat=True).distinct()
    for index, grade in enumerate(grades):
        members = SectionEnrollment.objects.filter(enrollment_id__in=list(students)[index :: len(grades)])
        StageResult.objects.filter(section_enrollment_id__in=members.values("id"), closed_at__isnull=False).update(
            average=grade, final_average=grade
        )


def enrich() -> None:  # noqa: PLR0915
    from django.utils import timezone

    from apps.academic import frequency
    from apps.academic.models import Attendance, Lesson
    from apps.communication.models import Announcement, AnnouncementRecipient
    from apps.curriculum.models import Section
    from apps.enrollment.models import Contract, Enrollment, SectionEnrollment
    from apps.finance.models import DiscountGrant, DiscountType, PaymentPlan
    from apps.identity.models import User
    from apps.institution.models import AcademicPeriod, CalendarEvent, Unit
    from apps.people.models import Person

    now, today = timezone.now(), timezone.localdate()
    for login, name in STAFF.items():
        user = User.objects.get(email=f"{login}@perf.example.com")
        User.objects.filter(id=user.id).update(display_name=name)
        Person.objects.filter(user_id=user.id).update(full_name=name)
    units = list(Unit.objects.order_by("code"))
    for unit, name in zip(units, UNITS, strict=True):
        Unit.objects.filter(id=unit.id).update(name=name)

    # Comunicados
    kept = list(Announcement.objects.order_by("-published_at")[: len(ANNOUNCEMENTS)])
    Announcement.objects.exclude(id__in=[a.id for a in kept]).delete()
    for item, (title, body, needs_ack) in zip(kept, ANNOUNCEMENTS, strict=True):
        Announcement.objects.filter(id=item.id).update(title=title, body=body, requires_ack=needs_ack)
        if needs_ack:
            read = AnnouncementRecipient.objects.filter(announcement=item, read_at__isnull=False)
            ids = list(read.values_list("id", flat=True))
            read.filter(id__in=ids[: len(ids) * 9 // 10]).update(acknowledged_at=now)

    # Calendário, em todas as unidades
    CalendarEvent.objects.bulk_create(
        CalendarEvent(unit=unit, kind=kind, title=title, start_date=today + timedelta(days=ahead),
                      end_date=today + timedelta(days=ahead + length), suspends_classes=suspends)
        for unit in units for kind, title, ahead, length, suspends in EVENTS
    )  # fmt: skip

    exams_on_weekdays(today)

    # Conteúdo das aulas, chamadas por fazer e alunos com muitas faltas
    Lesson.objects.update(content="Revisão do capítulo e exercícios em dupla.")
    period_ids = list(AcademicPeriod.objects.filter(status="in_progress").values_list("id", flat=True))
    first = User.objects.get(email="prof0@perf.example.com")
    mine = Section.objects.filter(
        teaching_assignments__teacher_id__in=Person.objects.filter(user_id=first.id).values("teacher__id")
    ).order_by("code")
    for section in mine[:3]:
        Lesson.objects.create(
            section_id=section.id, unit_id=section.unit_id, academic_period_id=section.academic_period_id,
            date=today, class_hours=D(1), plan="Leitura orientada e correção da tarefa.",
        )  # fmt: skip
    active = Enrollment.objects.filter(academic_period_id__in=period_ids, status="active").order_by("id")
    for enrollment in active[:3]:
        rows = Attendance.objects.filter(
            section_enrollment_id__in=SectionEnrollment.objects.filter(enrollment=enrollment).values("id")
        ).order_by("lesson_id")
        ids = list(rows.values_list("id", flat=True))
        Attendance.objects.filter(id__in=ids[::6]).update(status="absent", absent_hours=1)
    frequency.raise_alerts()

    # Rematrículas pedidas, uma com falha no contrato, e um desconto para a Direção decidir
    following = {p.unit_id: p for p in AcademicPeriod.objects.filter(status="planned")}
    from apps.curriculum.models import ClassGroup

    renewed = 0
    for current in active.order_by("-id"):
        group = ClassGroup.objects.filter(
            academic_period_id=following[current.unit_id].id, level__sequence=2
        ).select_related("level").first()  # fmt: skip
        if ClassGroup.objects.get(id=current.class_group_id).level.sequence != 1 or group is None:
            continue
        renewed += 1
        created = Enrollment.objects.create(
            student_id=current.student_id, unit_id=current.unit_id, academic_period_id=group.academic_period_id,
            program_id=current.program_id, curriculum_id=group.level.curriculum_id, level_id=group.level_id,
            class_group_id=group.id, financial_guardian_id=current.financial_guardian_id, kind="re_enrollment",
        )  # fmt: skip
        if renewed == 1:
            contract = Contract.objects.filter(enrollment=current).first()
            assert contract is not None  # noqa: S101
            contract.pk, contract._state.adding = None, True
            contract.enrollment, contract.status, contract.external_id = created, "sent", ""
            contract.id = type(contract)._meta.pk.get_default()
            contract.signed_at = None
            contract.save()
        if renewed == RE_ENROLLMENTS:
            break
    kind, _ = DiscountType.objects.get_or_create(
        name="Bolsa social", defaults={"kind": "scholarship", "default_percent": D(30)}
    )
    finance = User.objects.get(email="finance0@perf.example.com")
    for enrollment, state in zip(active[5:7], ("pending", "approved"), strict=True):
        DiscountGrant.objects.create(
            enrollment_id=enrollment.id, student_id=enrollment.student_id, unit_id=enrollment.unit_id,
            discount_type=kind, percent=D(30), status=state, reason="Renda familiar comprovada.",
            requested_by=finance.id,
        )  # fmt: skip
    for plan in PaymentPlan.objects.select_related(None):
        PaymentPlan.objects.filter(id=plan.id).update(name=plan.name.replace("Anual", "Fundamental em 12x"))


def main() -> None:
    # Sempre este banco: os ajustes não podem cair no banco usado pela medição de desempenho.
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.perf"
    os.environ["PERF_DATABASE_NAME"] = DATABASE
    django.setup()
    from django.db import transaction
    from django_tenants.utils import tenant_context

    from apps.platform.models import Tenant
    from perf import seed

    only_enrich = "--so-ajustes" in sys.argv  # repete só a segunda parte, se ela tiver falhado
    sys.argv = ["seed", "--students", str(STUDENTS)]
    if not only_enrich:
        seed.main()
    tenant = Tenant.objects.get(slug=seed.SLUG)
    Tenant.objects.filter(id=tenant.id).update(display_name="Colégio Horizonte", legal_name="Colégio Horizonte Ltda.")
    with tenant_context(tenant), transaction.atomic():
        enrich()
        spread_grades()
        requests_and_reminders()
    sys.stdout.write("Escola fictícia pronta.\n")


if __name__ == "__main__":
    main()
