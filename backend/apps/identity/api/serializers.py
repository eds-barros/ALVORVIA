"""Serializers da API de autenticação (contrato em docs/api/openapi.yaml)."""

from __future__ import annotations

from rest_framework import serializers


class LoginSerializer(serializers.Serializer):  # type: ignore[type-arg]
    login = serializers.CharField(max_length=254, help_text="E-mail ou CPF")
    password = serializers.CharField(max_length=256, trim_whitespace=False)


class MfaVerifySerializer(serializers.Serializer):  # type: ignore[type-arg]
    preauth_token = serializers.CharField(max_length=2000)
    code = serializers.CharField(max_length=20, help_text="Código TOTP (6 dígitos) ou de recuperação")


class SelectContextSerializer(serializers.Serializer):  # type: ignore[type-arg]
    preauth_token = serializers.CharField(max_length=2000)
    target = serializers.RegexField(
        r"^(platform|tenant:[0-9a-f-]{36})$", help_text="'platform' ou 'tenant:<uuid>', conforme as opções recebidas"
    )


class RefreshSerializer(serializers.Serializer):  # type: ignore[type-arg]
    refresh = serializers.CharField(max_length=2000)


class OptionalPreauthSerializer(serializers.Serializer):  # type: ignore[type-arg]
    preauth_token = serializers.CharField(max_length=2000, required=False, allow_blank=True)


class MfaConfirmSerializer(OptionalPreauthSerializer):
    code = serializers.RegexField(r"^[0-9]{6}$")


class PasswordForgotSerializer(serializers.Serializer):  # type: ignore[type-arg]
    login = serializers.CharField(max_length=254)


class PasswordResetSerializer(serializers.Serializer):  # type: ignore[type-arg]
    uid = serializers.CharField(max_length=100)
    token = serializers.CharField(max_length=200)
    new_password = serializers.CharField(max_length=256, trim_whitespace=False)


class PasswordChangeSerializer(serializers.Serializer):  # type: ignore[type-arg]
    current_password = serializers.CharField(max_length=256, trim_whitespace=False)
    new_password = serializers.CharField(max_length=256, trim_whitespace=False)


class InvitationAcceptSerializer(serializers.Serializer):  # type: ignore[type-arg]
    token = serializers.CharField(max_length=2000)
    password = serializers.CharField(max_length=256, trim_whitespace=False)
    display_name = serializers.CharField(max_length=120, required=False, allow_blank=True)


# ------------------------------------------------------------------ respostas (documentação OpenAPI)


class TenantRefSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    slug = serializers.CharField()
    display_name = serializers.CharField()


class SessionUserSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    display_name = serializers.CharField()
    email = serializers.EmailField()
    has_mfa = serializers.BooleanField()


class SessionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    user = SessionUserSerializer()
    tenant = TenantRefSerializer(allow_null=True)
    amr = serializers.ListField(child=serializers.CharField())

    def get_fields(self) -> dict[str, serializers.Field]:  # type: ignore[type-arg]
        # "context" não pode ser atributo de classe: sobrescreveria ``Serializer.context``.
        fields = super().get_fields()
        fields["context"] = serializers.ChoiceField(choices=["tenant", "support", "platform"])
        return fields


class ContextOptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    target = serializers.CharField()
    type = serializers.ChoiceField(choices=["tenant", "platform"])
    tenant = TenantRefSerializer(allow_null=True)


class LoginResultSerializer(serializers.Serializer):  # type: ignore[type-arg]
    status = serializers.ChoiceField(choices=["authenticated", "mfa_required", "select_tenant", "mfa_setup_required"])
    access = serializers.CharField(required=False)
    refresh = serializers.CharField(required=False)
    access_expires_in = serializers.IntegerField(required=False)
    session = SessionSerializer(required=False)
    preauth_token = serializers.CharField(required=False)
    options = ContextOptionSerializer(many=True, required=False)
    recovery_codes = serializers.ListField(child=serializers.CharField(), required=False)


class TokenPairSerializer(serializers.Serializer):  # type: ignore[type-arg]
    access = serializers.CharField()
    refresh = serializers.CharField()
    access_expires_in = serializers.IntegerField()
    session = SessionSerializer()


class MfaSetupResultSerializer(serializers.Serializer):  # type: ignore[type-arg]
    secret = serializers.CharField()
    otpauth_uri = serializers.CharField()
    qr_svg = serializers.CharField()


class RecoveryCodesSerializer(serializers.Serializer):  # type: ignore[type-arg]
    recovery_codes = serializers.ListField(child=serializers.CharField())
