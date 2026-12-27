"""Diário e frequência: HU-ACA-001 e HU-ACA-006 (RF-ACA-001, RF-ACA-018; RN-ACA-001, 006, 008, 009)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.core.cache import cache
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.academic import frequency
from apps.academic.models import (
    Attendance,
    AttendanceAlert,
    GradingScheme,
    GradingSchemeAssignment,
    Lesson,
    StageResult,
)
from apps.audit.models import AuditEntry
from apps.communication.models import EmailDelivery
from apps.core.models import OutboxEvent
from apps.core.tasks import run_event_handler
from apps.curriculum import class_services
from apps.curriculum.models import CurriculumComponent, Section
from apps.enrollment.models import SectionEnrollment
from apps.enrollment.tests.test_enrollment_api import (  # noqa: F401
    _enroll,
    _member,
    _post,
    _session,
    world,
)
from apps.institution.models import AcademicPeriod, CalendarEvent, GradingPeriod
from apps.people import services as people
from apps.people.models import GuardianshipLink, PedagogicalAccommodation, Person

pytestmark = pytest.mark.postgres

BASE = "/api/v1/academic"
TODAY = timezone.localdate()
#: Período que cerca o dia de hoje, para o teste valer em qualquer época do ano.
START, END = TODAY - timedelta(days=120), TODAY + timedelta(days=120)


@pytest.fixture
def school(api: Any, world: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    """Lia e Caio no 1º A; Ana leciona Matemática (não Português); todos os dias são letivos."""
    from apps.platform.services.catalog import set_tenant_module

    tenant = world["tenant"]
    set_tenant_module(tenant, "academic", enabled=True, reason="teste")
    with schema_context(tenant.schema_name):
        class_services.ClassGroup.objects.filter(id=world["group"]).update(capacity=5)
        AcademicPeriod.objects.filter(id=world["period"]).update(
            start_date=START, end_date=END, status="in_progress", school_weekdays=[1, 2, 3, 4, 5, 6, 7]
        )
        GradingPeriod.objects.filter(academic_period_id=world["period"]).delete()
        for seq, (name, first, last, deadline) in enumerate(
            [
                ("1ª etapa", START, TODAY - timedelta(days=31), TODAY - timedelta(days=20)),
                ("2ª etapa", TODAY - timedelta(days=30), END, END + timedelta(days=10)),
            ],
            start=1,
        ):
            GradingPeriod.objects.create(
                academic_period_id=world["period"], sequence=seq, name=name,
                start_date=first, end_date=last, entry_deadline=deadline,
            )  # fmt: skip
    host = _session(api, tenant, _member(tenant, make_member, "secretary"))
    for student, guardian in (("child", "mother"), ("adult", "adult_person")):
        created = _enroll(api, host, world, student, guardian).json()
        world[f"{student}_enrollment"] = created["id"]
        assert _post(api, host, f"/enrollments/{created['id']}/confirm/").status_code == 200
    teacher_user = _member(tenant, make_member, "teacher")
    with schema_context(tenant.schema_name):
        SectionEnrollment.objects.update(start_date=START)
        sections = {x.component.subject.code: x.id for x in Section.objects.select_related("component__subject")}
        person = people.create_person(
            people.PersonInput(full_name="Ana Docente", birth_date=date(1985, 1, 1)), confirm_duplicate=True
        )
        Person.objects.filter(id=person.id).update(user_id=teacher_user.id)
        teacher = people.create_teacher(person.id, people.TeacherInput(highest_degree="bachelor", regime="hourly"))
        class_services.TeachingAssignment.objects.create(
            section_id=sections["MAT"], teacher_id=teacher.id, valid_from=START
        )
    return {
        **world, "math": sections["MAT"], "port": sections["POR"], "teacher": teacher.id,
        "teacher_user": teacher_user,
    }  # fmt: skip


@pytest.fixture
def teacher(api: Any, school: dict[str, Any]) -> dict[str, Any]:
    school["host"] = _session(api, school["tenant"], school["teacher_user"])
    return school


def _call(api: Any, w: dict[str, Any], method: str, path: str, body: Any = None) -> Any:
    return getattr(api, method)(f"{BASE}{path}", body, format="json", HTTP_HOST=w["host"])


def _lesson(api: Any, w: dict[str, Any], on: date = TODAY, section: str = "math", **extra: Any) -> Any:
    return _call(api, w, "post", f"/sections/{w[section]}/lessons/", {"date": str(on), **extra})


def _entry(detail: dict[str, Any], name: str, status: str, justification: str = "") -> dict[str, Any]:
    row = next(r for r in detail["roster"] if r["student_name"] == name)
    return {
        "section_enrollment_id": row["section_enrollment_id"], "status": status, "justification": justification,
    }  # fmt: skip


def _take(api: Any, w: dict[str, Any], detail: dict[str, Any], *entries: Any, **extra: Any) -> Any:
    path = f"/lessons/{detail['lesson']['id']}/attendance/"
    return _call(api, w, "put", path, {"entries": list(entries), **extra})


def test_chamada_com_todos_presentes_por_padrao(api: Any, teacher: dict[str, Any]) -> None:
    with schema_context(teacher["tenant"].schema_name):
        PedagogicalAccommodation.objects.create(student_id=teacher["child"], description="Sentar na frente")
    created = _lesson(api, teacher, class_hours="2", content="Frações")
    assert created.status_code == 201, created.json()
    detail = created.json()
    assert [(r["student_name"], r["status"]) for r in detail["roster"]] == [
        ("Caio Adulto", "present"), ("Lia Souza", "present"),
    ]  # fmt: skip
    assert detail["roster"][1]["accommodations"] == ["Sentar na frente"]
    assert (detail["can_edit"], detail["needs_reason"], detail["lesson"]["attendance_taken_at"]) == (True, False, None)

    without_reason = _take(api, teacher, detail, _entry(detail, "Lia Souza", "justified"))
    assert without_reason.json()["code"] == "justification_required"
    saved = _take(api, teacher, detail, _entry(detail, "Lia Souza", "justified", "Consulta médica"))
    assert saved.status_code == 200, saved.json()
    assert (saved.json()["lesson"]["absent_total"], saved.json()["roster"][1]["justification"]) == (
        1, "Consulta médica",
    )  # fmt: skip

    diary = _call(api, teacher, "get", f"/sections/{teacher['math']}/").json()
    lia = next(r for r in diary["students"] if r["student_name"] == "Lia Souza")
    # RN-ACA-008: a falta justificada continua contando.
    assert (lia["given_hours"], lia["absent_hours"], lia["justified_hours"], lia["attendance_pct"]) == (
        "2.00", "2.00", "2.00", "0.0",
    )  # fmt: skip
    with schema_context(teacher["tenant"].schema_name):
        entries = AuditEntry.objects.filter(entity_type="academic.Lesson")
        assert entries.count() == 2
        assert "Consulta" not in str(list(entries.values_list("changes", flat=True)))


def test_mudar_a_carga_ajusta_as_faltas_e_data_fica_travada(api: Any, teacher: dict[str, Any]) -> None:
    detail = _lesson(api, teacher).json()
    _take(api, teacher, detail, _entry(detail, "Lia Souza", "absent"))
    path = f"/lessons/{detail['lesson']['id']}/"
    changed = _call(api, teacher, "put", path, {"date": str(TODAY), "class_hours": "3"})
    assert changed.status_code == 200
    with schema_context(teacher["tenant"].schema_name):
        assert set(Attendance.objects.values_list("absent_hours", flat=True)) == {Decimal("0"), Decimal("3")}
    moved = _call(api, teacher, "put", path, {"date": str(TODAY - timedelta(days=1))})
    assert moved.json()["code"] == "attendance_taken"
    assert _call(api, teacher, "delete", path).json()["code"] == "attendance_taken"


def test_professor_so_alcanca_as_proprias_turmas(api: Any, teacher: dict[str, Any]) -> None:
    assert _lesson(api, teacher, section="port").status_code == 403
    assert _call(api, teacher, "get", f"/sections/{teacher['port']}/").status_code == 403
    assert _call(api, teacher, "get", f"/sections/{uuid.uuid4()}/").status_code == 404
    assert _call(api, teacher, "get", "/sections/").status_code == 403
    assert _call(api, teacher, "get", "/attendance-alerts/").status_code == 403
    assert _call(api, teacher, "get", "/overview/").status_code == 403
    mine = _call(api, teacher, "get", "/my-sections/").json()
    assert [(x["subject_name"], x["students_total"], x["teacher_names"]) for x in mine] == [
        ("Matemática", 2, ["Ana Docente"])
    ]
    with schema_context(teacher["tenant"].schema_name):
        class_services.TeachingAssignment.objects.update(valid_until=TODAY - timedelta(days=5))
    # Fora da alocação não lança; das aulas do período em que respondia, sim.
    assert _lesson(api, teacher).status_code == 403
    assert _lesson(api, teacher, TODAY - timedelta(days=6)).status_code == 201


def test_professor_so_ve_adaptacoes_dos_seus_alunos(api: Any, teacher: dict[str, Any]) -> None:
    """HU-CAD-004: adaptações pedagógicas só de quem está nas turmas em que o professor leciona hoje."""
    with schema_context(teacher["tenant"].schema_name):
        PedagogicalAccommodation.objects.create(student_id=teacher["child"], description="Tempo adicional")
    path = f"/api/v1/people/students/{teacher['child']}/accommodations/"

    def see() -> Any:
        return api.get(path, HTTP_HOST=teacher["host"])

    assert [x["description"] for x in see().json()] == ["Tempo adicional"]
    with schema_context(teacher["tenant"].schema_name):
        SectionEnrollment.objects.filter(section_id=teacher["math"]).update(end_date=TODAY)
    assert see().status_code == 404  # o aluno saiu da turma
    with schema_context(teacher["tenant"].schema_name):
        SectionEnrollment.objects.update(end_date=None)
        class_services.TeachingAssignment.objects.update(valid_until=TODAY - timedelta(days=1))
    assert see().status_code == 404  # o professor deixou a turma


def test_datas_prazo_e_calendario(api: Any, teacher: dict[str, Any]) -> None:
    late = _lesson(api, teacher, TODAY - timedelta(days=40))
    assert (late.status_code, late.json()["code"]) == (422, "entry_deadline_passed")
    assert _lesson(api, teacher, END + timedelta(days=1)).json()["code"] == "date_without_stage"
    assert list(_lesson(api, teacher, class_hours="0").json()["errors"]) == ["class_hours"]
    future = _lesson(api, teacher, TODAY + timedelta(days=1), plan="Revisão")
    assert future.status_code == 201
    assert _take(api, teacher, future.json()).json()["code"] == "lesson_in_future"
    assert _call(api, teacher, "delete", f"/lessons/{future.json()['lesson']['id']}/").status_code == 204
    with schema_context(teacher["tenant"].schema_name):
        CalendarEvent.objects.create(
            unit_id=teacher["unit"], kind="holiday", title="Feriado", start_date=TODAY, end_date=TODAY,
            suspends_classes=True,
        )  # fmt: skip
    assert _lesson(api, teacher).json()["code"] == "not_school_day"
    with schema_context(teacher["tenant"].schema_name):
        GradingPeriod.objects.filter(sequence=2).update(status="closed")
    assert _lesson(api, teacher, TODAY - timedelta(days=1)).json()["code"] == "stage_closed"


def test_direcao_corrige_com_justificativa_e_secretaria_so_consulta(
    api: Any, school: dict[str, Any], make_member: Any
) -> None:
    tenant = school["tenant"]
    school["host"] = _session(api, tenant, _member(tenant, make_member, "director"))
    old = TODAY - timedelta(days=40)
    assert _lesson(api, school, old).json()["code"] == "reason_required"
    created = _lesson(api, school, old, reason="Diário em papel digitado depois")
    assert created.status_code == 201, created.json()
    detail = created.json()
    assert detail["needs_reason"] is True
    saved = _take(api, school, detail, _entry(detail, "Lia Souza", "justified", "Atestado"), reason="Idem")
    assert saved.status_code == 200
    with schema_context(tenant.schema_name):
        reasons = set(AuditEntry.objects.filter(entity_type="academic.Lesson").values_list("reason", flat=True))
        assert "Idem" in reasons

    school["host"] = _session(api, tenant, _member(tenant, make_member, "secretary"))
    seen = _call(api, school, "get", f"/lessons/{detail['lesson']['id']}/").json()
    assert (seen["can_edit"], seen["roster"][1]["status"], seen["roster"][1]["justification"]) == (
        False, "justified", "",
    )  # fmt: skip
    assert _lesson(api, school).status_code == 403
    rows = _call(api, school, "get", f"/sections/?unit_id={school['unit']}").json()["results"]
    assert {(r["subject_name"], r["lessons_total"], r["lessons_pending"]) for r in rows} == {
        ("Matemática", 1, 0), ("Português", 0, 0),
    }  # fmt: skip
    with schema_context(tenant.schema_name):
        AcademicPeriod.objects.filter(id=school["period"]).update(status="closed")
    assert _call(api, school, "get", "/sections/").json()["results"] == []
    assert len(_call(api, school, "get", f"/sections/?academic_period_id={school['period']}").json()["results"]) == 2

    school["host"] = _session(api, tenant, _member(tenant, make_member, "secretary", school["other"]))
    assert _call(api, school, "get", f"/sections/{school['math']}/").status_code == 403
    assert _call(api, school, "get", "/sections/").json()["results"] == []


def test_hoje_mostra_turmas_e_aulas_sem_chamada(api: Any, teacher: dict[str, Any]) -> None:
    pending = _lesson(api, teacher, TODAY - timedelta(days=2)).json()["lesson"]["id"]
    current = _lesson(api, teacher).json()["lesson"]["id"]
    body = _call(api, teacher, "get", "/today/").json()
    assert [x["subject_name"] for x in body["sections"]] == ["Matemática"]
    assert [x["id"] for x in body["lessons"]] == [current]
    assert [x["id"] for x in body["pending"]] == [pending]


def test_aluno_transferido_nao_aparece_depois_da_saida(api: Any, teacher: dict[str, Any]) -> None:
    before = _lesson(api, teacher, TODAY - timedelta(days=3)).json()
    after = _lesson(api, teacher).json()
    for detail in (before, after):
        _take(api, teacher, detail, _entry(detail, "Lia Souza", "absent"))
    with schema_context(teacher["tenant"].schema_name):
        SectionEnrollment.objects.filter(enrollment_id=teacher["child_enrollment"]).update(
            status="ended", end_date=TODAY
        )
    seen = _call(api, teacher, "get", f"/lessons/{after['lesson']['id']}/").json()
    assert [r["student_name"] for r in seen["roster"]] == ["Caio Adulto"]
    diary = _call(api, teacher, "get", f"/sections/{teacher['math']}/").json()
    lia = next(r for r in diary["students"] if r["student_name"] == "Lia Souza")
    # Só conta a aula de quando ela ainda estava na turma.
    assert (lia["is_current"], lia["given_hours"], lia["absent_hours"]) == (False, "1.00", "1.00")
    stale = _take(api, teacher, after, _entry(after, "Lia Souza", "absent"))
    assert stale.json()["code"] == "roster_changed"


def test_alerta_de_faltas_avisa_familia_e_direcao_uma_vez(api: Any, teacher: dict[str, Any], make_member: Any) -> None:
    tenant = teacher["tenant"]
    mother = _member(tenant, make_member, "guardian")
    restricted = _member(tenant, make_member, "guardian")
    director = _member(tenant, make_member, "director")
    detail = _lesson(api, teacher, class_hours="10").json()
    _take(api, teacher, detail, _entry(detail, "Lia Souza", "absent"))
    with schema_context(tenant.schema_name):
        Person.objects.filter(id=teacher["mother"]).update(user_id=mother.id)
        father = people.create_person(
            people.PersonInput(full_name="Pai Restrito", birth_date=date(1980, 1, 1)), confirm_duplicate=True
        )
        Person.objects.filter(id=father.id).update(user_id=restricted.id)
        GuardianshipLink.objects.create(
            student_id=teacher["child"],
            guardian_id=father.id,
            relationship="father",
            access_restricted=True,
            restriction_document_id=uuid.uuid4(),
        )
        # Limite: 2 disciplinas × 10 h × 25% = 5 h; 10 h de falta passam dos dois percentuais.
        CurriculumComponent.objects.update(workload_hours=10)
        assert frequency.raise_alerts() == 1
        assert frequency.raise_alerts() == 0
        assert set(AttendanceAlert.objects.values_list("threshold_pct", "limit_hours")) == {
            (50, Decimal("5")), (80, Decimal("5")),
        }  # fmt: skip
        event = OutboxEvent.objects.get(event_type="AttendanceThresholdReached")
        assert event.payload["threshold_pct"] == 80
        run_event_handler.run(str(event.id), "apps.communication.handlers.attendance_threshold_reached")
        mails = {m.user_id: m.body for m in EmailDelivery.objects.filter(category="attendance")}
        assert set(mails) == {mother.id, director.id}
        assert "Lia Souza chegaram a 80%" in mails[mother.id]

    teacher["host"] = _session(api, tenant, director)
    rows = _call(api, teacher, "get", "/attendance-alerts/").json()["results"]
    assert {(r["student_name"], r["threshold_pct"]) for r in rows} == {("Lia Souza", 50), ("Lia Souza", 80)}
    # Painel: dois alertas da mesma aluna contam uma vez, e os antigos saem.
    assert _call(api, teacher, "get", "/overview/").json()["students_flagged"] == 1
    with schema_context(tenant.schema_name):
        AttendanceAlert.objects.update(created_at=timezone.now() - timedelta(days=9))
    assert _call(api, teacher, "get", "/overview/").json()["students_flagged"] == 0

    teacher["host"] = _session(api, tenant, mother)
    body = _call(api, teacher, "get", f"/portal/students/{teacher['child']}/frequency/").json()
    assert (body[0]["absent_hours"], body[0]["limit_hours"], body[0]["attendance_pct"]) == ("10.00", "5.00", "0.0")
    assert [x["subject_name"] for x in body[0]["subjects"]] == ["Matemática", "Português"]
    assert _call(api, teacher, "get", f"/portal/students/{teacher['adult']}/frequency/").status_code == 404
    teacher["host"] = _session(api, tenant, restricted)
    assert _call(api, teacher, "get", f"/portal/students/{teacher['child']}/frequency/").status_code == 404


def test_modulo_desligado_bloqueia(api: Any, teacher: dict[str, Any]) -> None:
    from apps.platform.services.catalog import set_tenant_module

    set_tenant_module(teacher["tenant"], "academic", enabled=False, reason="teste")
    assert _call(api, teacher, "get", "/today/").status_code == 403
    with schema_context(teacher["tenant"].schema_name):
        assert not Lesson.objects.exists()


def test_volume_nao_muda_as_consultas_e_painel_conta_aulas(
    api: Any, school: dict[str, Any], make_member: Any, count_queries: Any
) -> None:
    """RNF-DES-01: diários, fechamento, resultados e painel com muitas turmas."""
    school["host"] = _session(api, school["tenant"], _member(school["tenant"], make_member, "director"))
    paths = ("/sections/", "/closings/", "/results/", "/overview/")

    def read() -> list[int]:
        return [count_queries(lambda path=path: _call(api, school, "get", path)) for path in paths]

    few = read()
    with schema_context(school["tenant"].schema_name):
        base = class_services.ClassGroup.objects.get(id=school["group"])
        for n in range(30):
            class_services.create_class_group(
                class_services.ClassGroupInput(
                    unit_id=base.unit_id, academic_period_id=base.academic_period_id, level_id=base.level_id,
                    name=f"Volume {n:02}", shift="morning", capacity=5,
                ),
                actor_id=uuid.uuid4(),
            )  # fmt: skip
        Lesson.objects.bulk_create(
            Lesson(
                section_id=section, unit_id=school["unit"], academic_period_id=school["period"],
                date=TODAY + timedelta(days=ahead), class_hours=1,
            )
            for section in Section.objects.values_list("id", flat=True) for ahead in (0, 1)
        )  # fmt: skip
    assert read() == few
    body = _call(api, school, "get", "/sections/?page=3").json()
    assert (body["count"], len(body["results"])) == (62, 12)
    overview = _call(api, school, "get", "/overview/").json()
    assert (overview["lessons_pending"], overview["closings_overdue"], overview["results_to_compute"]) == (62, 62, 0)
    school["host"] = _session(
        api, school["tenant"], _member(school["tenant"], make_member, "secretary", school["other"])
    )
    assert set(_call(api, school, "get", "/overview/").json().values()) == {0}


def test_graficos_do_painel(api: Any, teacher: dict[str, Any], make_member: Any) -> None:
    """Desempenho em % da nota máxima, por aluno, e frequência em horas-aula."""
    tenant = teacher["tenant"]
    created = _lesson(api, teacher).json()
    assert _take(api, teacher, created, _entry(created, "Lia Souza", "justified", "Atestado")).status_code == 200
    with schema_context(tenant.schema_name):
        math = Section.objects.select_related("component").get(id=teacher["math"])
        scheme = GradingScheme.objects.create(
            name="Até 20", kind="numeric", max_value=20, decimal_places=1, passing_grade=12, final_passing_grade=12,
        )  # fmt: skip
        GradingSchemeAssignment.objects.create(
            scheme=scheme, curriculum_id=math.component.curriculum_id, level_id=None, kind="numeric"
        )
        stage = GradingPeriod.objects.filter(academic_period_id=teacher["period"]).earliest("sequence")
        members = {
            m.enrollment.student_id: m.id
            for m in SectionEnrollment.objects.filter(section_id=math.id).select_related("enrollment")
        }
        for student, average, closed in (("child", 19, True), ("adult", 9, True)):
            StageResult.objects.create(
                section_enrollment_id=members[teacher[student]], grading_period_id=stage.id, final_average=average,
                closed_at=timezone.now() if closed else None,
            )  # fmt: skip
    assert _call(api, teacher, "get", "/charts/").status_code == 403
    teacher["host"] = _session(api, tenant, _member(tenant, make_member, "director"))
    body = _call(api, teacher, "get", "/charts/").json()
    # 19 de 20 = 95%; 9 de 20 = 45%.
    assert body["performance"] == {"average_pct": "70.0", "students": 2, "bands": [1, 0, 0, 1]}
    attendance = body["attendance"]
    assert attendance["attendance_pct"] == "50.0" and attendance["absent"] == attendance["justified"]
    with schema_context(tenant.schema_name):
        StageResult.objects.update(closed_at=None)
    # O resultado vale por 15 minutos.
    assert _call(api, teacher, "get", "/charts/").json() == body
    cache.clear()
    assert _call(api, teacher, "get", "/charts/").json()["performance"]["average_pct"] is None
    teacher["host"] = _session(api, tenant, _member(tenant, make_member, "secretary", teacher["other"]))
    empty = _call(api, teacher, "get", "/charts/").json()
    assert empty["performance"]["students"] == 0 and empty["attendance"]["attendance_pct"] is None
