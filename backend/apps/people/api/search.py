"""Busca geral do backoffice: ``POST /api/v1/people/search/`` (arquitetura de informação §5).

Alunos, responsáveis, equipe e turmas em uma só chamada. É ``POST`` porque o termo pode ser um nome ou um CPF, e a
URL vai para logs. Cada grupo exige a permissão da própria tela: sem ela, volta vazio. Alunos e turmas seguem o
escopo por unidade; responsáveis e equipe são do cadastro único da instituição (ADR-0028). O CPF só é aceito
completo, e a consulta por ele fica na auditoria, sem o número.
"""

from __future__ import annotations

import uuid
from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import request_access, scope_queryset
from apps.audit.interfaces import AuditAction, record
from apps.curriculum.interfaces import class_group_names, class_groups_query
from apps.enrollment.interfaces import student_enrollments
from apps.institution.interfaces import period_names, running_periods, unit_names
from apps.people import selectors
from apps.people.models import Student

PEOPLE_VIEW = "people.person.view"
CLASS_VIEW = "curriculum.class.view"
LIMIT = 6


class SearchTermSerializer(serializers.Serializer):  # type: ignore[type-arg]
    q = serializers.CharField(min_length=2, max_length=100, help_text="Nome, RA, CPF completo ou turma")


class FoundStudentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    person_id = serializers.UUIDField()
    name = serializers.CharField()
    registration_number = serializers.CharField()
    class_group_name = serializers.CharField(help_text="Turma atual; vazio sem matrícula ativa")
    unit_name = serializers.CharField()


class FoundPersonSerializer(serializers.Serializer):  # type: ignore[type-arg]
    person_id = serializers.UUIDField()
    name = serializers.CharField()
    roles = serializers.ListField(child=serializers.CharField())


class FoundClassGroupSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()
    period_name = serializers.CharField()
    unit_name = serializers.CharField()


class SearchResultSerializer(serializers.Serializer):  # type: ignore[type-arg]
    students = FoundStudentSerializer(many=True)
    people = FoundPersonSerializer(many=True, help_text="Responsáveis, professores e funcionários")
    class_groups = FoundClassGroupSerializer(many=True)


def _students(request: Request, term: str) -> list[dict[str, Any]]:
    found = list(scope_queryset(request, selectors.global_students(term), PEOPLE_VIEW)[:LIMIT])
    running = {p.id for p in running_periods()}
    current: dict[uuid.UUID, uuid.UUID] = {}
    for e in student_enrollments([st.id for st in found]):
        if e.status == "active" and e.class_group_id and e.academic_period_id in running:
            current.setdefault(e.student_id, e.class_group_id)
    groups, units = class_group_names(set(current.values())), unit_names({st.unit_id for st in found})
    return [_student_row(st, groups.get(current.get(st.id), ""), units) for st in found]  # type: ignore[arg-type]


def _student_row(st: Student, group: str, units: dict[uuid.UUID, str]) -> dict[str, Any]:
    return {
        "person_id": st.person_id, "name": st.person.display_name, "registration_number": st.registration_number,
        "class_group_name": group, "unit_name": units.get(st.unit_id, ""),
    }  # fmt: skip


def _people(term: str) -> list[dict[str, Any]]:
    found = selectors.with_roles(list(selectors.global_people(term)[:LIMIT]))
    return [{"person_id": p.id, "name": p.display_name, "roles": selectors.person_roles(p)} for p in found]


def _class_groups(request: Request, term: str) -> list[dict[str, Any]]:
    scope = scope_queryset(request, class_groups_query(), CLASS_VIEW)
    found = list(scope.filter(name__icontains=term).order_by("name", "id")[:LIMIT])
    periods, units = period_names({g.academic_period_id for g in found}), unit_names({g.unit_id for g in found})
    return [
        {
            "id": g.id, "name": g.name, "period_name": periods.get(g.academic_period_id, ""),
            "unit_name": units.get(g.unit_id, ""),
        }
        for g in found
    ]  # fmt: skip


class GlobalSearchView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["people"], request=SearchTermSerializer, responses={200: SearchResultSerializer},
        operation_id="people_search", summary="Busca geral",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = SearchTermSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        term = " ".join(data.validated_data["q"].split())
        sees_people = request_access(request).has(PEOPLE_VIEW)
        body = {
            "students": _students(request, term) if sees_people else [],
            "people": _people(term) if sees_people else [],
            "class_groups": _class_groups(request, term),
        }
        if sees_people and selectors.full_cpf(term):
            record(
                AuditAction.VIEW_SENSITIVE, entity_type="people.Person", fields_viewed=["cpf"],
                reason="Busca geral por CPF completo",
            )  # fmt: skip
        return Response(SearchResultSerializer(body).data, headers={"Cache-Control": "no-store"})
