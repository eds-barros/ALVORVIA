"""API de acesso do tenant: ``/api/v1/access/`` (RF-IAM-005, RF-IAM-006, RF-PLT-008)."""

from __future__ import annotations

import uuid
from dataclasses import asdict
from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access import members, services
from apps.access.api import serializers as s
from apps.access.models import Permission, Role, RoleAssignment
from apps.access.policies import HasPermission, request_access
from apps.access.selectors import active_assignments
from apps.core.api.pagination import PAGE_PARAMS, paged, paginated_schema
from apps.core.api.request import actor_id, tenant_of, user_of
from apps.core.exceptions import NotFoundError
from apps.identity.interfaces import get_member, list_members, resend_invitation, session_claims, user_display
from apps.platform.interfaces import enabled_modules, list_support_grants

TAG = ["access"]


class AccessView(APIView):
    permission_classes = [IsAuthenticated, HasPermission]


class MeView(APIView):
    """Permissões, perfis e módulos do usuário na instituição (alimenta menus do frontend)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(tags=TAG, responses={200: s.MeSerializer}, operation_id="access_me")
    def get(self, request: Request) -> Response:
        access = request_access(request)
        claims = session_claims(request)
        tenant = tenant_of(request)
        body = {
            "user_id": str(actor_id(request)),
            "display_name": user_of(request).display_name,
            "context": claims.ctx,
            "tenant": {
                "id": str(tenant.id),
                "slug": tenant.slug,
                "display_name": tenant.display_name,
                "status": tenant.status,
            },
            "roles": sorted(access.roles),
            "permissions": sorted(access.permissions),
            "modules": sorted(enabled_modules(tenant)),
            "unit_scopes": {k: (None if v is None else sorted(str(u) for u in v)) for k, v in access.scopes.items()},
        }
        return Response(body, headers={"Cache-Control": "no-store"})


class PermissionListView(AccessView):
    required_permission = "access.role.view"

    @extend_schema(tags=TAG, responses={200: s.PermissionSerializer(many=True)}, operation_id="access_permissions_list")
    def get(self, request: Request) -> Response:
        qs = Permission.objects.filter(is_active=True).order_by("code")
        return Response(s.PermissionSerializer(qs, many=True).data)


def _role_input(data: dict[str, Any]) -> services.RoleInput:
    return services.RoleInput(
        code=data["code"],
        name=data["name"],
        description=data.get("description", ""),
        permissions=data["permissions"],
        requires_mfa=data.get("requires_mfa", False),
    )


class RoleListView(AccessView):
    permission_map = {"GET": "access.role.view", "POST": "access.role.manage"}

    @extend_schema(tags=TAG, responses={200: s.RoleSerializer(many=True)}, operation_id="access_roles_list")
    def get(self, request: Request) -> Response:
        qs = Role.objects.filter(is_hidden=False).prefetch_related("permissions").order_by("-is_system", "name")
        return Response(s.RoleSerializer(qs, many=True).data)

    @extend_schema(
        tags=TAG, request=s.RoleWriteSerializer, responses={201: s.RoleSerializer}, operation_id="access_roles_create"
    )
    def post(self, request: Request) -> Response:
        data = s.RoleWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        role = services.create_role(_role_input(data.validated_data), actor_id=actor_id(request))
        return Response(s.RoleSerializer(role).data, status=status.HTTP_201_CREATED)


class RoleDetailView(AccessView):
    permission_map = {"GET": "access.role.view", "PUT": "access.role.manage", "DELETE": "access.role.manage"}

    def _role(self, role_id: uuid.UUID) -> Role:
        role = Role.objects.filter(id=role_id, is_hidden=False).prefetch_related("permissions").first()
        if role is None:
            raise NotFoundError("Perfil não encontrado.")
        return role

    @extend_schema(tags=TAG, responses={200: s.RoleSerializer}, operation_id="access_roles_retrieve")
    def get(self, request: Request, role_id: uuid.UUID) -> Response:
        return Response(s.RoleSerializer(self._role(role_id)).data)

    @extend_schema(
        tags=TAG, request=s.RoleWriteSerializer, responses={200: s.RoleSerializer}, operation_id="access_roles_update"
    )
    def put(self, request: Request, role_id: uuid.UUID) -> Response:
        data = s.RoleWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.update_role(role_id, _role_input(data.validated_data), actor_id=actor_id(request))
        return Response(s.RoleSerializer(self._role(role_id)).data)

    @extend_schema(tags=TAG, responses={204: None}, operation_id="access_roles_destroy")
    def delete(self, request: Request, role_id: uuid.UUID) -> Response:
        services.delete_role(role_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


def _member_bodies(found: list[Any]) -> list[dict[str, Any]]:
    assignments: dict[uuid.UUID, list[RoleAssignment]] = {}
    roles = active_assignments(*(m.user_id for m in found)).filter(role__is_hidden=False).select_related("role")
    for a in roles:
        assignments.setdefault(a.user_id, []).append(a)
    return [_member_row(m, assignments.get(m.user_id, [])) for m in found]


def _member_body(member: Any) -> dict[str, Any]:
    return _member_bodies([member])[0]


def _member_row(member: Any, assignments: list[RoleAssignment]) -> dict[str, Any]:
    return {
        "user_id": member.user_id,
        "email": member.email,
        "display_name": member.display_name,
        "status": member.status,
        "has_mfa": member.has_mfa,
        "invited_at": member.invited_at,
        "activated_at": member.activated_at,
        "last_access_at": member.last_access_at,
        "roles": assignments,
    }


class MemberListView(AccessView):
    permission_map = {"GET": "access.user.view", "POST": "access.user.manage"}

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("search", str), OpenApiParameter("status", str), *PAGE_PARAMS],
        responses={200: paginated_schema("MemberPage", s.MemberSerializer)},
        operation_id="access_users_list",
    )
    def get(self, request: Request) -> Response:
        found = list_members(
            tenant_of(request).id,
            status=request.query_params.get("status") or None,
            search=request.query_params.get("search", "")[:100],
        )
        return paged(self, request, found, lambda page: s.MemberSerializer(_member_bodies(page), many=True).data)

    @extend_schema(
        tags=TAG, request=s.InviteSerializer, responses={201: s.MemberSerializer}, operation_id="access_users_invite"
    )
    def post(self, request: Request) -> Response:
        data = s.InviteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user_id = members.invite_member(
            tenant_id=tenant_of(request).id,
            email=data.validated_data["email"],
            display_name=data.validated_data["display_name"],
            roles=[members.RoleGrant(**g) for g in data.validated_data["roles"]],
            actor_id=actor_id(request),
        )
        member = get_member(tenant_of(request).id, user_id)
        return Response(s.MemberSerializer(_member_body(member)).data, status=status.HTTP_201_CREATED)


class MemberDetailView(AccessView):
    required_permission = "access.user.view"

    @extend_schema(tags=TAG, responses={200: s.MemberSerializer}, operation_id="access_users_retrieve")
    def get(self, request: Request, user_id: uuid.UUID) -> Response:
        member = get_member(tenant_of(request).id, user_id)
        if member is None:
            raise NotFoundError("Usuário não vinculado a esta instituição.")
        return Response(s.MemberSerializer(_member_body(member)).data)


class MemberRolesView(AccessView):
    required_permission = "access.user.manage"

    @extend_schema(
        tags=TAG,
        request=s.RoleGrantSerializer,
        responses={201: s.AssignmentSerializer},
        operation_id="access_users_assign_role",
    )
    def post(self, request: Request, user_id: uuid.UUID) -> Response:
        if get_member(tenant_of(request).id, user_id) is None:
            raise NotFoundError("Usuário não vinculado a esta instituição.")
        data = s.RoleGrantSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        g = data.validated_data
        assignment = services.assign_role(
            user_id=user_id,
            role_code=g["role"],
            unit_id=g["unit_id"],
            valid_from=g["valid_from"],
            valid_until=g["valid_until"],
            actor_id=actor_id(request),
        )
        return Response(s.AssignmentSerializer(assignment).data, status=status.HTTP_201_CREATED)


class MemberRoleDetailView(AccessView):
    required_permission = "access.user.manage"

    @extend_schema(tags=TAG, responses={204: None}, operation_id="access_users_revoke_role")
    def delete(self, request: Request, user_id: uuid.UUID, assignment_id: uuid.UUID) -> Response:
        if not RoleAssignment.objects.filter(id=assignment_id, user_id=user_id).exists():
            raise NotFoundError("Atribuição não encontrada.")
        services.revoke_assignment(assignment_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class MemberStatusView(AccessView):
    required_permission = "access.user.manage"

    @extend_schema(
        tags=TAG, request=s.MemberStatusSerializer, responses={204: None}, operation_id="access_users_set_status"
    )
    def post(self, request: Request, user_id: uuid.UUID) -> Response:
        data = s.MemberStatusSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        members.change_member_status(
            tenant_id=tenant_of(request).id,
            user_id=user_id,
            status=data.validated_data["status"],
            actor_id=actor_id(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MemberResendInvitationView(AccessView):
    required_permission = "access.user.manage"

    @extend_schema(tags=TAG, request=None, responses={202: None}, operation_id="access_users_resend_invitation")
    def post(self, request: Request, user_id: uuid.UUID) -> Response:
        if not resend_invitation(tenant_of(request).id, user_id):
            raise NotFoundError("Não há convite pendente para este usuário.", code="invitation_not_pending")
        return Response(status=status.HTTP_202_ACCEPTED)


class SupportGrantListView(AccessView):
    required_permission = "access.support_grant.manage"

    @extend_schema(
        tags=TAG, responses={200: s.SupportGrantSerializer(many=True)}, operation_id="access_support_grants_list"
    )
    def get(self, request: Request) -> Response:
        grants = list_support_grants(tenant_of(request).id)
        names = user_display([g.support_user_id for g in grants])
        body = [{**asdict(g), "support_user_name": names.get(g.support_user_id, "")} for g in grants]
        return Response(s.SupportGrantSerializer(body, many=True).data)

    @extend_schema(
        tags=TAG,
        request=s.SupportGrantCreateSerializer,
        responses={201: s.SupportGrantSerializer},
        operation_id="access_support_grants_create",
    )
    def post(self, request: Request) -> Response:
        data = s.SupportGrantCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        g = members.grant_support(tenant_id=tenant_of(request).id, actor_id=actor_id(request), **data.validated_data)
        names = user_display([g.support_user_id])
        body = {**asdict(g), "support_user_name": names.get(g.support_user_id, "")}
        return Response(s.SupportGrantSerializer(body).data, status=status.HTTP_201_CREATED)


class SupportGrantRevokeView(AccessView):
    required_permission = "access.support_grant.manage"

    @extend_schema(tags=TAG, request=None, responses={204: None}, operation_id="access_support_grants_revoke")
    def post(self, request: Request, grant_id: uuid.UUID) -> Response:
        members.revoke_support(tenant_id=tenant_of(request).id, grant_id=grant_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
