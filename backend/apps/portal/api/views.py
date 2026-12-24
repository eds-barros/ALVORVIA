"""API do portal: ``/api/v1/portal/`` (RF-POR-001, HU-POR-001).

- ``context/``: alunos que o usuário acompanha (o próprio e os vinculados como responsável, exceto
  com acesso restrito, RN-CAD-005) e instituições em que tem vínculo ativo;
- ``students/{id}/``: dados básicos de um desses alunos. Aluno sem vínculo responde **404**, sem
  revelar se existe.

Exige o módulo ``portal`` contratado. Não há permissão de perfil: o vínculo é a autorização.
"""

from __future__ import annotations

import uuid
from typing import Any

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import ModuleEnabled
from apps.core.api.request import actor_id, tenant_of, user_of
from apps.core.exceptions import NotFoundError
from apps.finance.interfaces import paid_by_user
from apps.identity.interfaces import active_tenant_ids
from apps.institution.interfaces import unit_names
from apps.people.interfaces import PortalStudent, portal_students
from apps.platform.interfaces import primary_domains, tenants_by_ids
from apps.portal.api import serializers as s

TAG = ["portal"]


class PortalView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = "portal"


def _students(request: Request) -> list[PortalStudent]:
    return portal_students(actor_id(request), timezone.localdate())


def _student_rows(request: Request, students: list[PortalStudent]) -> list[dict[str, Any]]:
    units = unit_names({st.unit_id for st in students})
    paid = paid_by_user(actor_id(request))
    return [
        {
            "id": st.student_id,
            "name": st.name,
            "registration_number": st.registration_number,
            "unit_name": units.get(st.unit_id, ""),
            "status": st.status,
            "relationship": st.relationship,
            "is_financial": st.is_financial,
            "is_payer": st.student_id in paid,
        }
        for st in students
    ]


class PortalContextView(PortalView):
    @extend_schema(tags=TAG, responses={200: s.PortalContextSerializer}, operation_id="portal_context")
    def get(self, request: Request) -> Response:
        current = tenant_of(request).id
        ids = active_tenant_ids(actor_id(request))
        domains = primary_domains(ids)
        institutions = [
            {"name": t.display_name, "domain": domains[t.id], "current": t.id == current}
            for t in tenants_by_ids(ids)
            if t.id in domains
        ]
        body = {
            "display_name": user_of(request).display_name,
            "students": _student_rows(request, _students(request)),
            "institutions": institutions,
        }
        return Response(body, headers={"Cache-Control": "no-store"})


class PortalStudentView(PortalView):
    @extend_schema(tags=TAG, responses={200: s.PortalStudentSerializer}, operation_id="portal_student")
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        match = [st for st in _students(request) if st.student_id == student_id]
        if not match:
            raise NotFoundError("Aluno não encontrado.", code="student_not_found")
        return Response(_student_rows(request, match)[0], headers={"Cache-Control": "no-store"})
