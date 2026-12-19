"""Serializers da API de acesso."""

from __future__ import annotations

from rest_framework import serializers

from apps.access.models import Permission, Role, RoleAssignment


class PermissionSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = Permission
        fields = ["code", "module", "description", "is_sensitive"]


class RoleSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = ["id", "code", "name", "description", "is_system", "requires_mfa", "permissions"]

    def get_permissions(self, role: Role) -> list[str]:
        return sorted(p.code for p in role.permissions.all())


class RoleWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.SlugField(max_length=60)
    name = serializers.CharField(max_length=80)
    description = serializers.CharField(allow_blank=True, required=False, default="")
    requires_mfa = serializers.BooleanField(required=False, default=False)
    permissions = serializers.ListField(child=serializers.CharField(max_length=120), allow_empty=True)


class RoleGrantSerializer(serializers.Serializer):  # type: ignore[type-arg]
    role = serializers.SlugField(max_length=60)
    unit_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    valid_from = serializers.DateField(required=False, allow_null=True, default=None)
    valid_until = serializers.DateField(required=False, allow_null=True, default=None)


class AssignmentSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    role = serializers.CharField(source="role.code")
    role_name = serializers.CharField(source="role.name")

    class Meta:
        model = RoleAssignment
        fields = ["id", "role", "role_name", "unit_id", "valid_from", "valid_until"]


class MemberSerializer(serializers.Serializer):  # type: ignore[type-arg]
    user_id = serializers.UUIDField()
    email = serializers.EmailField()
    display_name = serializers.CharField()
    status = serializers.CharField()
    has_mfa = serializers.BooleanField()
    invited_at = serializers.DateTimeField(allow_null=True)
    activated_at = serializers.DateTimeField(allow_null=True)
    last_access_at = serializers.DateTimeField(allow_null=True)
    roles = AssignmentSerializer(many=True)


class InviteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    email = serializers.EmailField(max_length=254)
    display_name = serializers.CharField(max_length=120)
    roles = RoleGrantSerializer(many=True)


class MemberStatusSerializer(serializers.Serializer):  # type: ignore[type-arg]
    status = serializers.ChoiceField(choices=["active", "suspended", "revoked"])


class SupportGrantSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    support_user_id = serializers.UUIDField()
    support_user_name = serializers.CharField()
    granted_by = serializers.UUIDField()
    ticket_reference = serializers.CharField()
    starts_at = serializers.DateTimeField()
    expires_at = serializers.DateTimeField()
    revoked_at = serializers.DateTimeField(allow_null=True)


class SupportGrantCreateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    support_email = serializers.EmailField()
    ticket_reference = serializers.CharField(max_length=60)
    expires_at = serializers.DateTimeField()


class MeTenantSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    slug = serializers.CharField()
    display_name = serializers.CharField()
    status = serializers.CharField()


class MeSerializer(serializers.Serializer):  # type: ignore[type-arg]
    user_id = serializers.UUIDField()
    display_name = serializers.CharField()
    tenant = MeTenantSerializer()
    roles = serializers.ListField(child=serializers.CharField())
    permissions = serializers.ListField(child=serializers.CharField())
    modules = serializers.ListField(child=serializers.CharField())
    unit_scopes = serializers.DictField(child=serializers.ListField(child=serializers.UUIDField(), allow_null=True))

    def get_fields(self) -> dict[str, serializers.Field]:  # type: ignore[type-arg]
        # "context" não pode ser atributo de classe: sobrescreveria ``Serializer.context``.
        fields = super().get_fields()
        fields["context"] = serializers.ChoiceField(choices=["tenant", "support"])
        return fields
