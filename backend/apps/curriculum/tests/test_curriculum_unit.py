"""Regras dos services da estrutura acadêmica e contrato público (interfaces)."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

import pytest
from django_tenants.utils import schema_context

from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum import interfaces, services
from apps.institution import services as institution

pytestmark = pytest.mark.postgres

ACTOR = uuid.uuid4()


def _errors(exc: pytest.ExceptionInfo[DomainError]) -> set[str]:
    return set((exc.value.errors or {}).keys())


def _comp(subject_id: uuid.UUID, **extra: Any) -> services.ComponentInput:
    return services.ComponentInput(subject_id=subject_id, workload_hours=Decimal("1"), **extra)


def _basic_program(code: str = "EF1") -> Any:
    data = services.ProgramInput(code=code, name="Fundamental", education_level="basic", stage="elementary_early")
    return services.create_program(data, actor_id=ACTOR)


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"code": "ação!"}, "code"),
        ({"name": "  "}, "name"),
        ({"education_level": "x"}, "education_level"),
        ({"education_level": "higher", "degree_type": ""}, "degree_type"),
        ({"modality": "x"}, "modality"),
    ],
)
def test_program_validation(tenants: list[Any], changes: dict[str, Any], field: str) -> None:
    base = {"code": "EF1", "name": "Fundamental", "education_level": "basic", "stage": "elementary_early"}
    with schema_context(tenants[0].schema_name), pytest.raises(DomainError) as exc:
        services.create_program(services.ProgramInput(**{**base, **changes}), actor_id=ACTOR)
    assert field in _errors(exc)


def test_program_update_and_level_lock(tenants: list[Any]) -> None:
    with schema_context(tenants[0].schema_name):
        program = _basic_program()
        other = _basic_program("EF2")
        data = services.ProgramInput(code="EF2", name="X", education_level="basic", stage="elementary_early")
        with pytest.raises(ConflictError):
            services.update_program(program.id, data, actor_id=ACTOR)
        services.create_curriculum(
            program.id, services.CurriculumInput(code="M1", valid_from_year=2027), actor_id=ACTOR
        )
        higher = services.ProgramInput(code="EF1", name="X", education_level="higher", degree_type="bachelor")
        with pytest.raises(DomainError) as exc:
            services.update_program(program.id, higher, actor_id=ACTOR)
        assert exc.value.code == "program_level_locked"
        renamed = services.update_program(
            other.id,
            services.ProgramInput(code="EF2", name="Anos finais", education_level="basic", stage="elementary_late"),
            actor_id=ACTOR,
        )
        assert renamed.name == "Anos finais"
        with pytest.raises(NotFoundError):
            services.get_program(uuid.uuid4())


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"valid_from_year": 1800}, "valid_from_year"),
        ({"lesson_duration_minutes": 0}, "lesson_duration_minutes"),
        ({"min_credits_per_period": 10}, "min_credits_per_period"),
    ],
)
def test_curriculum_validation_basic(tenants: list[Any], changes: dict[str, Any], field: str) -> None:
    with schema_context(tenants[0].schema_name):
        program = _basic_program()
        data = services.CurriculumInput(**{"code": "M1", "valid_from_year": 2027, **changes})
        with pytest.raises(DomainError) as exc:
            services.create_curriculum(program.id, data, actor_id=ACTOR)
        assert field in _errors(exc)


def test_draft_editing_rules(tenants: list[Any]) -> None:
    with schema_context(tenants[0].schema_name):
        program = _basic_program()
        curriculum = services.create_curriculum(
            program.id, services.CurriculumInput(code="M1", valid_from_year=2027), actor_id=ACTOR
        )
        updated = services.update_curriculum(
            curriculum.id,
            services.CurriculumInput(code="m1-b", valid_from_year=2028, lesson_duration_minutes=45),
            actor_id=ACTOR,
        )
        assert (updated.code, updated.lesson_duration_minutes) == ("M1-B", 45)
        with pytest.raises(DomainError):
            services.add_level(curriculum.id, services.LevelInput(sequence=0, name="X"), actor_id=ACTOR)
        with pytest.raises(DomainError):
            services.add_level(
                curriculum.id, services.LevelInput(sequence=1, name="X", reference_age=120), actor_id=ACTOR
            )
        level = services.add_level(curriculum.id, services.LevelInput(sequence=1, name="1º ano"), actor_id=ACTOR)
        level = services.update_level(level.id, services.LevelInput(sequence=1, name="1º ano A"), actor_id=ACTOR)
        assert level.name == "1º ano A"
        subject = services.create_subject(services.SubjectInput(code="MAT", name="Matemática"), actor_id=ACTOR)
        inactive = services.create_subject(
            services.SubjectInput(code="LAT", name="Latim", is_active=False), actor_id=ACTOR
        )
        bad = [
            (services.ComponentInput(subject_id=subject.id, workload_hours=Decimal("0")), "workload_hours"),
            (_comp(subject.id, credits=Decimal("-1")), "credits"),
            (_comp(subject.id, kind="x"), "kind"),
            (_comp(subject.id, kind="optional"), "kind"),
            (_comp(subject.id, assessment_type="x"), "assessment_type"),
            (_comp(subject.id, level_id=uuid.uuid4()), "level_id"),
            (services.ComponentInput(subject_id=uuid.uuid4(), workload_hours=Decimal("1")), "subject_id"),
            (services.ComponentInput(subject_id=inactive.id, workload_hours=Decimal("1")), "subject_id"),
        ]  # fmt: skip
        for data, field in bad:
            with pytest.raises(DomainError) as exc:
                services.add_component(curriculum.id, data, actor_id=ACTOR)
            assert field in _errors(exc), field
        component = services.add_component(
            curriculum.id, services.ComponentInput(subject_id=subject.id, workload_hours=Decimal("80")), actor_id=ACTOR
        )
        assert "Na educação básica, toda disciplina precisa de série ou ano." in services.activation_issues(curriculum)
        component = services.update_component(
            component.id,
            services.ComponentInput(subject_id=subject.id, workload_hours=Decimal("80"), level_id=level.id),
            actor_id=ACTOR,
        )
        services.delete_component(component.id, actor_id=ACTOR)
        services.delete_level(level.id, actor_id=ACTOR)
        for call in (
            lambda: services.get_level(level.id),
            lambda: services.get_component(component.id),
            lambda: services.get_curriculum(uuid.uuid4()),
            lambda: services.get_subject(uuid.uuid4()),
            lambda: services.delete_requisite(uuid.uuid4(), actor_id=ACTOR),
            lambda: services.update_room(uuid.uuid4(), _room(uuid.uuid4()), actor_id=ACTOR),
            lambda: services.delete_room(uuid.uuid4(), actor_id=ACTOR),
        ):
            with pytest.raises(NotFoundError):
                call()
        with pytest.raises(ConflictError):
            services.retire_curriculum(curriculum.id, actor_id=ACTOR)
        program.is_active = False
        program.save()
        assert "O curso está inativo." in services.activation_issues(services.get_curriculum(curriculum.id))


def _room(unit_id: uuid.UUID, **extra: Any) -> services.RoomInput:
    return services.RoomInput(unit_id=unit_id, code="101", name="Sala", capacity=30, **extra)


def test_room_validation_and_interfaces(tenants: list[Any]) -> None:
    with schema_context(tenants[0].schema_name):
        unit = institution.create_unit(
            institution.UnitInput(code="NORTE", name="Norte", kind="school", offers_basic=True), actor_id=ACTOR
        )
        admin_unit = institution.create_unit(
            institution.UnitInput(code="ADM", name="Sede", kind="administrative"), actor_id=ACTOR
        )
        for data in (
            _room(admin_unit.id),
            services.RoomInput(unit_id=unit.id, code="101", name="Sala", capacity=0),
            _room(unit.id, kind="x"),
            _room(unit.id, resources=["x" * 41]),
        ):
            with pytest.raises(DomainError):
                services.create_room(data, actor_id=ACTOR)
        room = services.create_room(_room(unit.id, resources=["projetor"]), actor_id=ACTOR)
        room = services.update_room(room.id, _room(unit.id, is_accessible=True), actor_id=ACTOR)
        assert room.is_accessible and room.resources == []

        program = _basic_program()
        assert not interfaces.program_offered_in(program.id, unit.id)
        services.set_program_units(program.id, [unit.id], actor_id=ACTOR)
        assert interfaces.program_offered_in(program.id, unit.id)
        assert services.changed_units(program.id, []) == {unit.id}
        assert interfaces.active_curricula(program.id) == []
