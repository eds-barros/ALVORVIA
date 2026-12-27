"""API de pessoas: ``/api/v1/people/`` (RF-CAD-001 a 010, RF-CAD-016).

Autorização: RBAC por ``permission_map``. O cadastro de pessoa é único no tenant (RN-CAD-008):
quem tem a permissão em alguma unidade consulta e edita os dados gerais. Aluno e funcionário
têm unidade e seguem o escopo por unidade (ABAC): fora do escopo, 404; criação fora, 403.
"""

from __future__ import annotations

import re
import uuid
from datetime import date
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, can_access_unit, request_access, scope_queryset
from apps.core import personal_data
from apps.core.api.pagination import PAGE_PARAMS, paged, paginated_schema
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.curriculum.interfaces import teacher_section_ids
from apps.documents.interfaces import UploadedFile, current_versions, versions_of
from apps.enrollment.interfaces import active_members
from apps.people import selectors, services
from apps.people.address_lookup import lookup_address
from apps.people.api import serializers as s
from apps.people.interfaces import teacher_for_user
from apps.people.models import (
    AuthorizedPickup,
    GuardianshipLink,
    PedagogicalAccommodation,
    Person,
    PersonDocument,
    SpecialNeed,
    Staff,
    Student,
    Teacher,
)
from apps.people.personal_data import data_subject

TAG = ["people"]
VIEW = "people.person.view"
MANAGE = "people.person.manage"
IDENTITY = "people.identity.view"
HEALTH_VIEW = "people.health.view"
HEALTH_MANAGE = "people.health.manage"
ACCOMMODATION_VIEW = "people.accommodation.view"
ANONYMIZE = "people.person.anonymize"


class PeopleView(APIView):
    permission_classes = [IsAuthenticated, HasPermission]


def _has(request: Request, permission: str) -> bool:
    return bool(request_access(request).has(permission))


def _ctx(request: Request) -> dict[str, Any]:
    return {"show_identity": _has(request, IDENTITY)}


def _require_unit(request: Request, permission: str, unit_id: uuid.UUID) -> None:
    if not can_access_unit(request, permission, unit_id):
        raise PermissionDeniedError("Você não tem permissão nesta unidade.", code="unit_out_of_scope")


def _person_qs() -> QuerySet[Person]:
    return Person.objects.filter(anonymized_at__isnull=True).select_related("student", "teacher", "staff")


def _person(person_id: uuid.UUID) -> Person:
    person = _person_qs().prefetch_related("contacts", "addresses", "emergency_contacts").filter(id=person_id).first()
    if person is None:
        raise NotFoundError("Pessoa não encontrada.", code="person_not_found")
    person.is_minor = services.is_minor(person.birth_date)  # type: ignore[attr-defined]
    return person


def _scoped(request: Request, qs: QuerySet[Any], obj_id: uuid.UUID, permission: str, unit_field: str) -> Any:
    obj = scope_queryset(request, qs, permission, unit_field=unit_field).filter(id=obj_id).first()
    if obj is None:
        raise NotFoundError("Registro não encontrado.")
    return obj


def _student(request: Request, student_id: uuid.UUID, permission: str) -> Student:
    student: Student = _scoped(request, Student.objects.select_related("person"), student_id, permission, "unit_id")
    student.pending = services.completeness_issues(student)  # type: ignore[attr-defined]
    return student


def _require_own_student(request: Request, student_id: uuid.UUID) -> None:
    """Quem não consulta o cadastro (o professor) só alcança alunos das turmas em que leciona hoje (perfis.md §4)."""
    if _has(request, VIEW):
        return
    teacher_id = teacher_for_user(actor_id(request))
    sections = teacher_section_ids(teacher_id, timezone.localdate()) if teacher_id else []
    if not active_members(sections).filter(enrollment__student_id=student_id, end_date__isnull=True).exists():
        raise NotFoundError("Registro não encontrado.")


def _person_detail(request: Request, person_id: uuid.UUID, code: int = status.HTTP_200_OK) -> Response:
    return Response(s.PersonDetailSerializer(_person(person_id), context=_ctx(request)).data, status=code)


def _valid(serializer_class: type[Any], request: Request) -> dict[str, Any]:
    data = serializer_class(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


# ------------------------------------------------------------------ pessoas


class PersonListView(PeopleView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("q", OpenApiTypes.STR), OpenApiParameter("role", OpenApiTypes.STR), *PAGE_PARAMS],
        responses={200: paginated_schema("PersonPage", s.PersonListSerializer)},
        operation_id="people_list",
    )
    def get(self, request: Request) -> Response:
        qs = selectors.search_people(
            request.query_params.get("q", "")[:100], role=request.query_params.get("role", "")[:20]
        )
        return paged(
            self, request, qs,
            lambda page: s.PersonListSerializer(selectors.with_roles(page), many=True, context=_ctx(request)).data,
        )  # fmt: skip

    @extend_schema(
        tags=TAG,
        request=s.PersonCreateSerializer,
        responses={201: s.PersonDetailSerializer},
        operation_id="people_create",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.PersonCreateSerializer, request)
        confirm = data.pop("confirm_duplicate")
        person = services.create_person(services.PersonInput(**data), confirm_duplicate=confirm)
        return _person_detail(request, person.id, status.HTTP_201_CREATED)


class PersonDuplicatesView(PeopleView):
    """Prévia de possível duplicidade antes de salvar (RN-CAD-001)."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("full_name", OpenApiTypes.STR, required=True),
            OpenApiParameter("birth_date", OpenApiTypes.DATE, required=True),
            OpenApiParameter("mother_name", OpenApiTypes.STR),
        ],
        responses={200: s.PersonRefSerializer(many=True)},
        operation_id="people_duplicates",
    )
    def get(self, request: Request) -> Response:
        try:
            birth = date.fromisoformat(request.query_params.get("birth_date", ""))
        except ValueError:
            return Response([])
        found = services.possible_duplicates(
            request.query_params.get("full_name", "")[:200], birth, request.query_params.get("mother_name", "")[:200]
        )
        return Response(s.PersonRefSerializer(found, many=True).data)


class PersonDetailView(PeopleView):
    permission_map = {"GET": VIEW, "PUT": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.PersonDetailSerializer}, operation_id="people_retrieve")
    def get(self, request: Request, person_id: uuid.UUID) -> Response:
        return _person_detail(request, person_id)

    @extend_schema(
        tags=TAG,
        request=s.PersonWriteSerializer,
        responses={200: s.PersonDetailSerializer},
        operation_id="people_update",
    )
    def put(self, request: Request, person_id: uuid.UUID) -> Response:
        services.update_person(person_id, services.PersonInput(**_valid(s.PersonWriteSerializer, request)))
        return _person_detail(request, person_id)


class PersonContactsView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.ContactsWriteSerializer, responses={200: s.PersonDetailSerializer},
        operation_id="people_contacts_update",
    )  # fmt: skip
    def put(self, request: Request, person_id: uuid.UUID) -> Response:
        items = _valid(s.ContactsWriteSerializer, request)["contacts"]
        services.set_contacts(person_id, [services.ContactInput(**item) for item in items])
        return _person_detail(request, person_id)


class PersonAddressesView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.AddressesWriteSerializer, responses={200: s.PersonDetailSerializer},
        operation_id="people_addresses_update",
    )  # fmt: skip
    def put(self, request: Request, person_id: uuid.UUID) -> Response:
        items = _valid(s.AddressesWriteSerializer, request)["addresses"]
        services.set_addresses(person_id, [services.AddressInput(**item) for item in items])
        return _person_detail(request, person_id)


class PersonEmergencyContactsView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.EmergencyContactsWriteSerializer, responses={200: s.PersonDetailSerializer},
        operation_id="people_emergency_contacts_update",
    )  # fmt: skip
    def put(self, request: Request, person_id: uuid.UUID) -> Response:
        items = _valid(s.EmergencyContactsWriteSerializer, request)["contacts"]
        services.set_emergency_contacts(person_id, [services.EmergencyContactInput(**item) for item in items])
        return _person_detail(request, person_id)


class PersonWardsView(PeopleView):
    """Alunos sob responsabilidade da pessoa, no escopo de unidades do ator (HU-CAD-003)."""

    required_permission = VIEW

    @extend_schema(tags=TAG, responses={200: s.WardSerializer(many=True)}, operation_id="people_wards")
    def get(self, request: Request, person_id: uuid.UUID) -> Response:
        _person(person_id)
        qs = GuardianshipLink.objects.select_related("student__person").filter(guardian_id=person_id)
        qs = scope_queryset(request, qs, VIEW, unit_field="student__unit_id")
        return Response(s.WardSerializer(qs, many=True).data)


class PersonAnonymizeView(PeopleView):
    required_permission = ANONYMIZE

    @extend_schema(tags=TAG, request=s.AnonymizeSerializer, responses={204: None}, operation_id="people_anonymize")
    def post(self, request: Request, person_id: uuid.UUID) -> Response:
        reason = _valid(s.AnonymizeSerializer, request)["reason"]
        subject = data_subject(person_id)
        if subject is None:
            raise NotFoundError("Pessoa não encontrada.", code="person_not_found")
        personal_data.erase(subject, reason=reason)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AddressLookupView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, responses={200: s.AddressLookupSerializer, 404: None}, operation_id="people_address_lookup"
    )
    def get(self, request: Request, postal_code: str) -> Response:
        info = lookup_address(re.sub(r"\D", "", postal_code)[:8])
        if info is None:
            raise NotFoundError("CEP não encontrado; preencha o endereço manualmente.", code="postal_code_not_found")
        return Response(s.AddressLookupSerializer(info).data)


# ------------------------------------------------------------------ alunos e vínculos


class PersonStudentView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.StudentWriteSerializer, responses={201: s.StudentSerializer},
        operation_id="people_student_create",
    )  # fmt: skip
    def post(self, request: Request, person_id: uuid.UUID) -> Response:
        data = _valid(s.StudentWriteSerializer, request)
        _require_unit(request, MANAGE, data["unit_id"])
        student = services.create_student(person_id, services.StudentInput(**data))
        return Response(s.StudentSerializer(_student(request, student.id, MANAGE)).data, status=status.HTTP_201_CREATED)


class StudentListView(PeopleView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", OpenApiTypes.UUID),
            OpenApiParameter("status", OpenApiTypes.STR),
            *PAGE_PARAMS,
        ],
        responses={200: paginated_schema("StudentPage", s.StudentSerializer)},
        operation_id="people_students_list",
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, Student.objects.select_related("person"), VIEW)
        qs = qs.filter(person__anonymized_at__isnull=True)
        unit_id = request.query_params.get("unit_id")
        if unit_id:
            try:
                qs = qs.filter(unit_id=uuid.UUID(unit_id))
            except ValueError:
                qs = qs.none()
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"][:12])
        return paged(
            self, request, qs.order_by("person__full_name", "id"),
            lambda page: s.StudentSerializer(services.students_with_issues(page), many=True).data,
        )  # fmt: skip


class StudentDetailView(PeopleView):
    permission_map = {"GET": VIEW, "PUT": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.StudentSerializer}, operation_id="people_students_retrieve")
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        return Response(s.StudentSerializer(_student(request, student_id, VIEW)).data)

    @extend_schema(
        tags=TAG, request=s.StudentWriteSerializer, responses={200: s.StudentSerializer},
        operation_id="people_students_update",
    )  # fmt: skip
    def put(self, request: Request, student_id: uuid.UUID) -> Response:
        _student(request, student_id, MANAGE)
        data = _valid(s.StudentWriteSerializer, request)
        _require_unit(request, MANAGE, data["unit_id"])
        services.update_student(student_id, services.StudentInput(**data))
        return Response(s.StudentSerializer(_student(request, student_id, MANAGE)).data)


class StudentGuardiansView(PeopleView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.GuardianshipSerializer(many=True)}, operation_id="people_guardians_list")
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        _student(request, student_id, VIEW)
        qs = GuardianshipLink.objects.select_related("guardian").filter(student_id=student_id).order_by("created_at")
        return Response(s.GuardianshipSerializer(qs, many=True).data)

    @extend_schema(
        tags=TAG, request=s.LinkCreateSerializer, responses={201: s.GuardianshipSerializer},
        operation_id="people_guardians_create",
    )  # fmt: skip
    def post(self, request: Request, student_id: uuid.UUID) -> Response:
        _student(request, student_id, MANAGE)
        data = _valid(s.LinkCreateSerializer, request)
        guardian_id = data.pop("guardian_id")
        link = services.link_guardian(student_id, guardian_id, services.LinkInput(**data))
        return Response(s.GuardianshipSerializer(link).data, status=status.HTTP_201_CREATED)


class GuardianshipDetailView(PeopleView):
    required_permission = MANAGE

    def _link(self, request: Request, link_id: uuid.UUID) -> GuardianshipLink:
        link: GuardianshipLink = _scoped(
            request, GuardianshipLink.objects.select_related("guardian"), link_id, MANAGE, "student__unit_id"
        )
        return link

    @extend_schema(
        tags=TAG, request=s.LinkWriteSerializer, responses={200: s.GuardianshipSerializer},
        operation_id="people_guardianships_update",
    )  # fmt: skip
    def put(self, request: Request, link_id: uuid.UUID) -> Response:
        self._link(request, link_id)
        link = services.update_link(link_id, services.LinkInput(**_valid(s.LinkWriteSerializer, request)))
        return Response(s.GuardianshipSerializer(link).data)

    @extend_schema(tags=TAG, responses={204: None}, operation_id="people_guardianships_delete")
    def delete(self, request: Request, link_id: uuid.UUID) -> Response:
        self._link(request, link_id)
        services.remove_link(link_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class StudentAccommodationsView(PeopleView):
    permission_map = {"GET": ACCOMMODATION_VIEW, "POST": HEALTH_MANAGE}

    @extend_schema(
        tags=TAG, responses={200: s.AccommodationSerializer(many=True)}, operation_id="people_accommodations_list"
    )
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        _student(request, student_id, ACCOMMODATION_VIEW)
        _require_own_student(request, student_id)
        qs = PedagogicalAccommodation.objects.filter(student_id=student_id).order_by("created_at")
        return Response(s.AccommodationSerializer(qs, many=True).data)

    @extend_schema(
        tags=TAG, request=s.AccommodationWriteSerializer, responses={201: s.AccommodationSerializer},
        operation_id="people_accommodations_create",
    )  # fmt: skip
    def post(self, request: Request, student_id: uuid.UUID) -> Response:
        _student(request, student_id, HEALTH_MANAGE)
        data = _valid(s.AccommodationWriteSerializer, request)
        item = services.add_accommodation(student_id, services.AccommodationInput(**data))
        return Response(s.AccommodationSerializer(item).data, status=status.HTTP_201_CREATED)


class AccommodationDetailView(PeopleView):
    required_permission = HEALTH_MANAGE

    @extend_schema(
        tags=TAG, request=s.AccommodationWriteSerializer, responses={200: s.AccommodationSerializer},
        operation_id="people_accommodations_update",
    )  # fmt: skip
    def put(self, request: Request, item_id: uuid.UUID) -> Response:
        _scoped(request, PedagogicalAccommodation.objects.all(), item_id, HEALTH_MANAGE, "student__unit_id")
        data = _valid(s.AccommodationWriteSerializer, request)
        return Response(
            s.AccommodationSerializer(services.update_accommodation(item_id, services.AccommodationInput(**data))).data
        )


class StudentPickupsView(PeopleView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.PickupSerializer(many=True)}, operation_id="people_pickups_list")
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        _student(request, student_id, VIEW)
        qs = AuthorizedPickup.objects.filter(student_id=student_id).order_by("name")
        return Response(s.PickupSerializer(qs, many=True).data)

    @extend_schema(
        tags=TAG, request=s.PickupWriteSerializer, responses={201: s.PickupSerializer},
        operation_id="people_pickups_create",
    )  # fmt: skip
    def post(self, request: Request, student_id: uuid.UUID) -> Response:
        _student(request, student_id, MANAGE)
        item = services.add_pickup(student_id, services.PickupInput(**_valid(s.PickupWriteSerializer, request)))
        return Response(s.PickupSerializer(item).data, status=status.HTTP_201_CREATED)


class PickupDetailView(PeopleView):
    required_permission = MANAGE

    @extend_schema(tags=TAG, responses={204: None}, operation_id="people_pickups_delete")
    def delete(self, request: Request, item_id: uuid.UUID) -> Response:
        _scoped(request, AuthorizedPickup.objects.all(), item_id, MANAGE, "student__unit_id")
        services.delete_pickup(item_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ saúde (dado sensível)


class PersonHealthReadView(PeopleView):
    """Consulta auditada (POST para levar a justificativa no corpo, fora de URLs e logs)."""

    required_permission = HEALTH_VIEW

    @extend_schema(
        tags=TAG, request=s.HealthReadSerializer, responses={200: s.HealthSerializer}, operation_id="people_health_read"
    )
    def post(self, request: Request, person_id: uuid.UUID) -> Response:
        reason = _valid(s.HealthReadSerializer, request)["reason"]
        view = selectors.read_health(person_id, reason=reason, reason_required=not _has(request, HEALTH_MANAGE))
        return Response(s.HealthSerializer({"record": view.record, "special_needs": view.special_needs}).data)


class PersonHealthView(PeopleView):
    required_permission = HEALTH_MANAGE

    @extend_schema(
        tags=TAG, request=s.HealthWriteSerializer, responses={200: s.HealthRecordSerializer},
        operation_id="people_health_update",
    )  # fmt: skip
    def put(self, request: Request, person_id: uuid.UUID) -> Response:
        record = services.set_health_record(person_id, services.HealthInput(**_valid(s.HealthWriteSerializer, request)))
        return Response(s.HealthRecordSerializer(record).data)


class PersonSpecialNeedsView(PeopleView):
    required_permission = HEALTH_MANAGE

    @extend_schema(
        tags=TAG, request=s.SpecialNeedWriteSerializer, responses={201: s.SpecialNeedSerializer},
        operation_id="people_special_needs_create",
    )  # fmt: skip
    def post(self, request: Request, person_id: uuid.UUID) -> Response:
        data = _valid(s.SpecialNeedWriteSerializer, request)
        need = services.add_special_need(person_id, services.SpecialNeedInput(**data))
        return Response(s.SpecialNeedSerializer(need).data, status=status.HTTP_201_CREATED)


class SpecialNeedDetailView(PeopleView):
    required_permission = HEALTH_MANAGE

    @extend_schema(
        tags=TAG, request=s.SpecialNeedWriteSerializer, responses={200: s.SpecialNeedSerializer},
        operation_id="people_special_needs_update",
    )  # fmt: skip
    def put(self, request: Request, need_id: uuid.UUID) -> Response:
        data = _valid(s.SpecialNeedWriteSerializer, request)
        return Response(
            s.SpecialNeedSerializer(services.update_special_need(need_id, services.SpecialNeedInput(**data))).data
        )

    @extend_schema(tags=TAG, responses={204: None}, operation_id="people_special_needs_delete")
    def delete(self, request: Request, need_id: uuid.UUID) -> Response:
        if not SpecialNeed.objects.filter(id=need_id).exists():
            raise NotFoundError("Registro não encontrado.")
        services.delete_special_need(need_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ professores e funcionários


def _teacher_qs() -> QuerySet[Teacher]:
    return Teacher.objects.select_related("person").prefetch_related("qualifications")


def _teacher_input(data: dict[str, Any]) -> services.TeacherInput:
    quals = [services.QualificationInput(**q) for q in data.pop("qualifications", [])]
    return services.TeacherInput(**data, qualifications=quals)


class PersonTeacherView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.TeacherWriteSerializer, responses={201: s.TeacherSerializer},
        operation_id="people_teacher_create",
    )  # fmt: skip
    def post(self, request: Request, person_id: uuid.UUID) -> Response:
        teacher = services.create_teacher(person_id, _teacher_input(_valid(s.TeacherWriteSerializer, request)))
        return Response(s.TeacherSerializer(_teacher_qs().get(id=teacher.id)).data, status=status.HTTP_201_CREATED)


class TeacherListView(PeopleView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG, parameters=PAGE_PARAMS, responses={200: paginated_schema("TeacherPage", s.TeacherSerializer)},
        operation_id="people_teachers_list",
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        qs = _teacher_qs().filter(person__anonymized_at__isnull=True).order_by("person__full_name", "id")
        return paged(self, request, qs, lambda page: s.TeacherSerializer(page, many=True).data)


class TeacherDetailView(PeopleView):
    permission_map = {"GET": VIEW, "PUT": MANAGE}

    def _get(self, teacher_id: uuid.UUID) -> Teacher:
        teacher: Teacher | None = _teacher_qs().filter(id=teacher_id).first()
        if teacher is None:
            raise NotFoundError("Professor não encontrado.", code="teacher_not_found")
        return teacher

    @extend_schema(tags=TAG, responses={200: s.TeacherSerializer}, operation_id="people_teachers_retrieve")
    def get(self, request: Request, teacher_id: uuid.UUID) -> Response:
        return Response(s.TeacherSerializer(self._get(teacher_id)).data)

    @extend_schema(
        tags=TAG, request=s.TeacherWriteSerializer, responses={200: s.TeacherSerializer},
        operation_id="people_teachers_update",
    )  # fmt: skip
    def put(self, request: Request, teacher_id: uuid.UUID) -> Response:
        self._get(teacher_id)
        services.update_teacher(teacher_id, _teacher_input(_valid(s.TeacherWriteSerializer, request)))
        return Response(s.TeacherSerializer(self._get(teacher_id)).data)


class PersonStaffView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.StaffWriteSerializer, responses={201: s.StaffSerializer}, operation_id="people_staff_create"
    )
    def post(self, request: Request, person_id: uuid.UUID) -> Response:
        data = _valid(s.StaffWriteSerializer, request)
        _require_unit(request, MANAGE, data["unit_id"])
        staff = services.create_staff(person_id, services.StaffInput(**data))
        return Response(s.StaffSerializer(staff).data, status=status.HTTP_201_CREATED)


class StaffListView(PeopleView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG, parameters=PAGE_PARAMS, responses={200: paginated_schema("StaffPage", s.StaffSerializer)},
        operation_id="people_staff_list",
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, Staff.objects.select_related("person"), VIEW)
        qs = qs.filter(person__anonymized_at__isnull=True).order_by("person__full_name", "id")
        return paged(self, request, qs, lambda page: s.StaffSerializer(page, many=True).data)


class StaffDetailView(PeopleView):
    permission_map = {"GET": VIEW, "PUT": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.StaffSerializer}, operation_id="people_staff_retrieve")
    def get(self, request: Request, staff_id: uuid.UUID) -> Response:
        return Response(
            s.StaffSerializer(_scoped(request, Staff.objects.select_related("person"), staff_id, VIEW, "unit_id")).data
        )

    @extend_schema(
        tags=TAG, request=s.StaffWriteSerializer, responses={200: s.StaffSerializer}, operation_id="people_staff_update"
    )
    def put(self, request: Request, staff_id: uuid.UUID) -> Response:
        _scoped(request, Staff.objects.all(), staff_id, MANAGE, "unit_id")
        data = _valid(s.StaffWriteSerializer, request)
        _require_unit(request, MANAGE, data["unit_id"])
        staff = services.update_staff(staff_id, services.StaffInput(**data))
        return Response(s.StaffSerializer(Staff.objects.select_related("person").get(id=staff.id)).data)


# ------------------------------------------------------------------ documentos e foto (HU-CAD-006)


def _upload(file: Any) -> UploadedFile:
    return UploadedFile(filename=str(getattr(file, "name", "arquivo")), data=file.read())


def _can_see_document(request: Request, kind: str) -> bool:
    if kind == PersonDocument.Kind.MEDICAL_REPORT:
        return _has(request, HEALTH_VIEW)
    return _has(request, IDENTITY)


def _can_upload_document(request: Request, kind: str) -> bool:
    if kind == PersonDocument.Kind.MEDICAL_REPORT:
        return _has(request, HEALTH_MANAGE)
    return _has(request, MANAGE)


def _documents_payload(items: list[PersonDocument]) -> list[dict[str, Any]]:
    versions = current_versions([item.document_id for item in items])
    return list(s.PersonDocumentSerializer(items, many=True, context={"versions": versions}).data)


def _visible_document(request: Request, item_id: uuid.UUID) -> PersonDocument:
    item = services.get_person_document(item_id)
    if not _can_see_document(request, item.kind):
        raise NotFoundError("Documento não encontrado.", code="document_not_found")
    return item


class PersonDocumentsView(PeopleView):
    """Documentos de identificação: perfis com ``people.identity.view``; laudos: ``people.health.view``."""

    permission_map = {"GET": VIEW, "POST": VIEW}

    @extend_schema(
        tags=TAG, responses={200: s.PersonDocumentSerializer(many=True)}, operation_id="people_documents_list"
    )
    def get(self, request: Request, person_id: uuid.UUID) -> Response:
        _person(person_id)
        items = [
            item
            for item in PersonDocument.objects.filter(person_id=person_id).order_by("kind", "-created_at")
            if _can_see_document(request, item.kind)
        ]
        return Response(_documents_payload(items))

    @extend_schema(
        tags=TAG,
        request={"multipart/form-data": s.PersonDocumentUploadSerializer},
        responses={201: s.PersonDocumentSerializer},
        operation_id="people_documents_create",
    )
    def post(self, request: Request, person_id: uuid.UUID) -> Response:
        data = _valid(s.PersonDocumentUploadSerializer, request)
        if not _can_upload_document(request, data["kind"]):
            raise PermissionDeniedError("Você não pode anexar este tipo de documento.", code="permission_denied")
        upload = _upload(data.pop("file"))
        item = services.add_person_document(person_id, services.PersonDocumentInput(**data), upload)
        return Response(_documents_payload([item])[0], status=status.HTTP_201_CREATED)


class PersonDocumentDetailView(PeopleView):
    required_permission = VIEW

    @extend_schema(tags=TAG, responses={204: None}, operation_id="people_documents_delete")
    def delete(self, request: Request, item_id: uuid.UUID) -> Response:
        item = _visible_document(request, item_id)
        if not _can_upload_document(request, item.kind):
            raise PermissionDeniedError("Você não pode excluir este documento.", code="permission_denied")
        services.remove_person_document(item_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class PersonDocumentVersionsView(PeopleView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG, responses={200: s.DocumentVersionSerializer(many=True)}, operation_id="people_document_versions"
    )
    def get(self, request: Request, item_id: uuid.UUID) -> Response:
        item = _visible_document(request, item_id)
        return Response(s.DocumentVersionSerializer(versions_of(item.document_id), many=True).data)

    @extend_schema(
        tags=TAG,
        request={"multipart/form-data": s.FileUploadSerializer},
        responses={201: s.PersonDocumentSerializer},
        operation_id="people_document_versions_create",
    )
    def post(self, request: Request, item_id: uuid.UUID) -> Response:
        item = _visible_document(request, item_id)
        if not _can_upload_document(request, item.kind):
            raise PermissionDeniedError("Você não pode enviar nova versão.", code="permission_denied")
        upload = _upload(_valid(s.FileUploadSerializer, request)["file"])
        item = services.new_document_version(item_id, upload)
        return Response(_documents_payload([item])[0], status=status.HTTP_201_CREATED)


class PersonDocumentReviewView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.DocumentReviewSerializer, responses={200: s.PersonDocumentSerializer},
        operation_id="people_documents_review",
    )  # fmt: skip
    def post(self, request: Request, item_id: uuid.UUID) -> Response:
        _visible_document(request, item_id)
        data = _valid(s.DocumentReviewSerializer, request)
        item = services.review_document(
            item_id, approve=data["approve"], reason=data["reason"], actor_id=actor_id(request)
        )
        return Response(_documents_payload([item])[0])


class PersonDocumentDownloadView(PeopleView):
    """URL temporária (POST para levar a justificativa no corpo; laudos exigem justificativa)."""

    required_permission = VIEW

    @extend_schema(
        tags=TAG, request=s.DownloadRequestSerializer, responses={200: s.DownloadSerializer},
        operation_id="people_documents_download",
    )  # fmt: skip
    def post(self, request: Request, item_id: uuid.UUID) -> Response:
        item = _visible_document(request, item_id)
        data = _valid(s.DownloadRequestSerializer, request)
        reason_required = item.kind == PersonDocument.Kind.MEDICAL_REPORT and not _has(request, HEALTH_MANAGE)
        if reason_required and len(data["reason"].strip()) < selectors.MIN_HEALTH_REASON:
            raise DomainError(
                "Informe a justificativa para abrir o laudo.",
                code="health_reason_required",
                errors={"reason": ["Mínimo de 10 caracteres."]},
            )
        download = services.person_document_download(item_id, version_id=data["version_id"], reason=data["reason"])
        return Response(s.DownloadSerializer(download).data)


class PersonPhotoView(PeopleView):
    permission_map = {"GET": VIEW, "PUT": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.DownloadSerializer}, operation_id="people_photo_retrieve")
    def get(self, request: Request, person_id: uuid.UUID) -> Response:
        return Response(s.DownloadSerializer(services.photo_download(person_id)).data)

    @extend_schema(
        tags=TAG,
        request={"multipart/form-data": s.FileUploadSerializer},
        responses={200: s.PersonDetailSerializer},
        operation_id="people_photo_update",
    )
    def put(self, request: Request, person_id: uuid.UUID) -> Response:
        services.set_photo(person_id, _upload(_valid(s.FileUploadSerializer, request)["file"]))
        return _person_detail(request, person_id)
